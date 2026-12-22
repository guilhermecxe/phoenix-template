"""Testes dos hooks do Claude Code: rastreio por sessão e bloqueio no Stop.

Reproduz o cenário de duas sessões no mesmo repositório: uma altera arquivos e deixa os gates
vermelhos; a outra só conversa e lê. Só a primeira pode ser bloqueada no Stop.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _skeleton import copy_phoenix  # noqa: E402


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout


class HooksBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name) / "projeto"
        # Só os arquivos do Phoenix: nada do código, dos evals ou dos gates do projeto real.
        copy_phoenix(self.repo)
        # Gate do projeto que falha enquanto existir o arquivo "quebrado.txt".
        (self.repo / "scripts/gates.d/30-teste.sh").write_text('[ ! -f quebrado.txt ]\n', encoding="utf-8")
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "config", "user.email", "t@t")
        git(self.repo, "config", "user.name", "t")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "init")

    def tearDown(self):
        self._tmp.cleanup()

    def hook(self, script, payload):
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.repo)}
        result = subprocess.run(
            [sys.executable, str(self.repo / ".claude/hooks" / script)],
            input=json.dumps(payload), capture_output=True, text=True, env=env, timeout=300,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout) if result.stdout.strip() else None

    def edit(self, session, rel, content="x\n"):
        (self.repo / rel).write_text(content, encoding="utf-8")
        self.hook("track_changes.py", {"session_id": session, "hook_event_name": "PostToolUse",
                                       "tool_name": "Write", "tool_input": {"file_path": rel}})

    def bash(self, session, action, tool_use_id="t1"):
        base = {"session_id": session, "tool_name": "Bash", "tool_use_id": tool_use_id,
                "tool_input": {"command": "..."}}
        self.hook("track_changes.py", {**base, "hook_event_name": "PreToolUse"})
        action()
        self.hook("track_changes.py", {**base, "hook_event_name": "PostToolUse", "tool_response": {}})

    def stop(self, session):
        return self.hook("stop_gates.py", {"session_id": session, "hook_event_name": "Stop"})


class TestHooksPorSessao(HooksBase):
    def test_sessao_que_so_le_nao_e_bloqueada_pelas_mudancas_de_outra(self):
        self.edit("editora", "quebrado.txt")
        self.bash("leitora", lambda: (self.repo / "spec/_template.md").read_text(encoding="utf-8"))
        self.assertIsNone(self.stop("leitora"))
        self.assertEqual(self.stop("editora")["decision"], "block")

    def test_bash_que_altera_arquivo_marca_a_sessao(self):
        self.bash("s", lambda: (self.repo / "quebrado.txt").write_text("x", encoding="utf-8"))
        self.assertEqual(self.stop("s")["decision"], "block")

    def test_bash_que_altera_arquivo_ja_modificado_marca_a_sessao(self):
        (self.repo / "quebrado.txt").write_text("de outra sessão", encoding="utf-8")
        self.bash("s", lambda: (self.repo / "quebrado.txt").write_text("formatado", encoding="utf-8"))
        self.assertEqual(self.stop("s")["decision"], "block")

    def test_edicao_fora_do_projeto_nao_marca(self):
        outside = Path(self._tmp.name) / "fora.txt"
        self.hook("track_changes.py", {"session_id": "s", "hook_event_name": "PostToolUse",
                                       "tool_name": "Write", "tool_input": {"file_path": str(outside)}})
        (self.repo / "quebrado.txt").write_text("de outra sessão", encoding="utf-8")
        self.assertIsNone(self.stop("s"))

    def test_marca_some_quando_os_gates_ficam_verdes(self):
        self.edit("s", "quebrado.txt")
        self.assertEqual(self.stop("s")["decision"], "block")
        (self.repo / "quebrado.txt").unlink()
        self.assertIsNone(self.stop("s"))
        self.assertFalse((self.repo / ".phoenix-state/changed-s").exists())
        (self.repo / "quebrado.txt").write_text("outra sessão quebrou de novo", encoding="utf-8")
        self.assertIsNone(self.stop("s"))  # sem nova edição desta sessão, não é cobrada de novo


class TestBashNoWindows(unittest.TestCase):
    """O hook Stop precisa do bash do Git for Windows; um "bash" sem caminho abriria o do WSL."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        sys.path.insert(0, str(TEMPLATE / ".claude/hooks"))
        import stop_gates
        self.find_bash = stop_gates.find_bash

    def tearDown(self):
        self._tmp.cleanup()
        sys.path.remove(str(TEMPLATE / ".claude/hooks"))

    def fake(self, *rels):
        for rel in rels:
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("", encoding="utf-8")

    def which(self, mapping):
        return lambda name: str(self.root / mapping[name]) if name in mapping else None

    def test_git_em_cmd_e_bash_em_bin(self):
        self.fake("Git/cmd/git.exe", "Git/bin/bash.exe")
        got = self.find_bash("nt", self.which({"git": "Git/cmd/git.exe", "bash": "Windows/System32/bash.exe"}), {})
        self.assertEqual(Path(got), (self.root / "Git/bin/bash.exe").resolve())

    def test_git_em_mingw64_e_bash_em_usr_bin(self):
        self.fake("Git/mingw64/bin/git.exe", "Git/usr/bin/bash.exe")
        got = self.find_bash("nt", self.which({"git": "Git/mingw64/bin/git.exe"}), {})
        self.assertEqual(Path(got), (self.root / "Git/usr/bin/bash.exe").resolve())

    def test_sem_git_no_path_procura_em_program_files(self):
        self.fake("PF/Git/bin/bash.exe")
        got = self.find_bash("nt", self.which({}), {"ProgramFiles": str(self.root / "PF")})
        self.assertEqual(Path(got), self.root / "PF/Git/bin/bash.exe")

    def test_nunca_usa_o_bash_do_wsl(self):
        self.fake("Windows/System32/bash.exe")
        self.assertIsNone(self.find_bash("nt", self.which({"bash": "Windows/System32/bash.exe"}), {}))

    def test_phoenix_bash_sobrepoe(self):
        self.assertEqual(self.find_bash("nt", self.which({}), {"PHOENIX_BASH": "D:/x/bash.exe"}), "D:/x/bash.exe")


class TestGatesQueNaoRodam(HooksBase):
    """Se o bash não consegue rodar o gates.sh, o Stop avisa e libera em vez de bloquear."""

    def stop_with_bash(self, bash):
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.repo), "PHOENIX_BASH": bash}
        result = subprocess.run([sys.executable, str(self.repo / ".claude/hooks/stop_gates.py")],
                                input=json.dumps({"session_id": "s"}), capture_output=True, text=True,
                                env=env, timeout=120)
        return json.loads(result.stdout)

    def test_bash_inexistente_libera_com_aviso(self):
        self.edit("s", "quebrado.txt")
        out = self.stop_with_bash(str(Path(self._tmp.name) / "nao-existe" / "bash"))
        self.assertNotIn("decision", out)
        self.assertIn("Os gates não rodaram", out["systemMessage"])

    def test_bash_que_nao_acha_o_script_libera_com_aviso(self):
        # Um "bash" falso que sai com 127, como o do WSL ao não achar o script.
        # No Windows um .sh não é executável, então o falso é um .cmd.
        if os.name == "nt":
            fake = Path(self._tmp.name) / "fake-bash.cmd"
            fake.write_text("@echo %1: No such file or directory>&2\r\n@exit /b 127\r\n", encoding="utf-8")
        else:
            fake = Path(self._tmp.name) / "fake-bash.sh"
            fake.write_text("#!/bin/sh\necho \"$1: No such file or directory\" >&2\nexit 127\n", encoding="utf-8")
            fake.chmod(0o755)
        self.edit("s", "quebrado.txt")
        out = self.stop_with_bash(str(fake))
        self.assertNotIn("decision", out)
        self.assertIn("código 127", out["systemMessage"])


if __name__ == "__main__":
    unittest.main()
