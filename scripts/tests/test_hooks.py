"""Testes dos hooks do Claude Code: rastreio por sessão e bloqueio no Stop.

Reproduz o cenário de duas sessões no mesmo repositório: uma altera arquivos e deixa os gates
vermelhos; a outra só conversa e lê. Só a primeira pode ser bloqueada no Stop.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parents[2]


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout


class TestHooksPorSessao(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name) / "projeto"
        shutil.copytree(TEMPLATE, self.repo, ignore=shutil.ignore_patterns(".git", "__pycache__", ".phoenix-state"))
        # Sem os testes das ferramentas na cópia: o Stop roda os gates, que rodariam estes testes de novo.
        (self.repo / "overlay").unlink(missing_ok=True)  # testa o modo completo, mesmo dentro de um overlay
        shutil.rmtree(self.repo / "scripts/tests")
        (self.repo / "scripts/tests").mkdir()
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


if __name__ == "__main__":
    unittest.main()
