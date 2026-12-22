"""Testes do instalador do modo overlay. Só biblioteca padrão; cria repositórios git temporários."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _skeleton import copy_phoenix  # noqa: E402


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.team = Path(self._tmp.name) / "projeto-equipe"
        self.team.mkdir()
        git(self.team, "init", "-q", "-b", "main")
        git(self.team, "config", "user.email", "t@t")
        git(self.team, "config", "user.name", "t")
        self.write("app.py", "print('oi')\n")
        self.write("CLAUDE.md", "# Regras da equipe\n")
        self.commit()
        self.phoenix = self.team / ".phoenix"
        copy_phoenix(self.phoenix)  # só os arquivos do processo, nunca o código do projeto
        git(self.phoenix, "init", "-q", "-b", "main")

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, rel, content):
        path = self.team / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def read(self, rel):
        return (self.team / rel).read_text(encoding="utf-8")

    def commit(self):
        git(self.team, "add", "-A", "--", ".", ":!.phoenix")
        git(self.team, "commit", "-qm", "x")

    def run_acoplar(self, *args):
        result = subprocess.run([sys.executable, str(self.phoenix / "scripts/acoplar.py"), *args],
                                capture_output=True, text=True)
        return result.returncode, result.stdout

    def exclude(self):
        path = self.team / ".git/info/exclude"
        return path.read_text(encoding="utf-8") if path.exists() else ""

    def snapshot(self):
        """Estado dos arquivos locais que o instalador toca."""
        rels = [".git/info/exclude", "CLAUDE.local.md", ".claude/settings.local.json", ".git/hooks/pre-commit"]
        state = {r: (self.team / r).read_text(encoding="utf-8") if (self.team / r).exists() else None for r in rels}
        state["skills"] = sorted(p.name for p in (self.team / ".claude/skills").glob("*")) \
            if (self.team / ".claude/skills").exists() else []
        return state


class TestInstalacao(Base):
    def test_instala_sem_sujar_o_git_da_equipe(self):
        code, out = self.run_acoplar()
        self.assertEqual(code, 0, out)
        self.assertEqual(git(self.team, "status", "--porcelain"), "")
        self.assertIn("@.phoenix/CLAUDE.overlay.md", self.read("CLAUDE.local.md"))
        hooks = json.loads(self.read(".claude/settings.local.json"))["hooks"]
        self.assertIn(".phoenix/.claude/hooks/guard_protected.py", hooks["PreToolUse"][0]["hooks"][0]["command"])
        self.assertIn(".phoenix/.claude/hooks/stop_gates.py", hooks["Stop"][0]["hooks"][0]["command"])
        for event in ("PostToolUse", "PostToolUseFailure"):
            self.assertIn(".phoenix/.claude/hooks/track_changes.py", hooks[event][0]["hooks"][0]["command"])
        self.assertIn("track_changes.py", hooks["PreToolUse"][1]["hooks"][0]["command"])
        for skill in ("iniciar", "mudanca", "extrair-spec", "regenerar"):
            self.assertTrue((self.team / f".claude/skills/{skill}/SKILL.md").exists(), skill)
        self.assertIn("phoenix-overlay", self.read(".git/hooks/pre-commit"))
        self.assertTrue((self.phoenix / "overlay").exists())
        self.assertEqual(git(self.phoenix, "config", "core.hooksPath").strip(), ".githooks")

    def test_idempotente(self):
        self.run_acoplar()
        first = self.snapshot()
        code, _ = self.run_acoplar()
        self.assertEqual(code, 0)
        self.assertEqual(self.snapshot(), first)
        self.assertEqual(self.exclude().count("phoenix-overlay:inicio"), 1)

    def test_preserva_configuracoes_pessoais_e_remove_so_o_que_instalou(self):
        self.write(".git/info/exclude", "# meus ignores\n*.log\n")
        self.write("CLAUDE.local.md", "Minhas notas pessoais.\n")
        mine = {"permissions": {"allow": ["Bash(npm test)"]},
                "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "echo meu-hook"}]}]}}
        self.write(".claude/settings.local.json", json.dumps(mine, indent=2) + "\n")
        before = self.snapshot()

        self.run_acoplar()
        settings = json.loads(self.read(".claude/settings.local.json"))
        self.assertEqual(settings["permissions"], mine["permissions"])
        self.assertEqual(len(settings["hooks"]["Stop"]), 2)
        self.assertIn("Minhas notas pessoais.", self.read("CLAUDE.local.md"))
        self.assertIn("*.log", self.exclude())

        code, _ = self.run_acoplar("--remover")
        self.assertEqual(code, 0)
        after = self.snapshot()
        self.assertEqual(after["CLAUDE.local.md"], before["CLAUDE.local.md"])
        self.assertEqual(after[".git/info/exclude"], before[".git/info/exclude"])
        self.assertEqual(json.loads(after[".claude/settings.local.json"]), mine)
        self.assertEqual(after["skills"], [])
        self.assertIsNone(after[".git/hooks/pre-commit"])

    def test_remover_sem_nada_previo_limpa_tudo(self):
        self.run_acoplar()
        self.run_acoplar("--remover")
        self.assertFalse((self.team / "CLAUDE.local.md").exists())
        self.assertFalse((self.team / ".claude").exists())
        self.assertNotIn("phoenix-overlay", self.exclude())
        self.assertTrue(self.phoenix.exists())  # o repositório privado nunca é apagado


class TestCasosDaEquipe(Base):
    def test_equipe_so_com_agents_md_continua_valendo(self):
        (self.team / "CLAUDE.md").unlink()
        self.write("AGENTS.md", "# Regras da equipe\n")
        self.commit()
        self.run_acoplar()
        self.assertIn("@AGENTS.md", self.read("CLAUDE.local.md"))

    def test_equipe_com_claude_md_nao_importa_agents(self):
        self.write("AGENTS.md", "# x\n")
        self.commit()
        self.run_acoplar()
        self.assertNotIn("@AGENTS.md", self.read("CLAUDE.local.md"))

    def test_equipe_com_hooks_path_nao_ganha_pre_commit(self):
        git(self.team, "config", "core.hooksPath", ".husky")
        code, out = self.run_acoplar()
        self.assertEqual(code, 0)
        self.assertIn("core.hooksPath", out)
        self.assertFalse((self.team / ".husky/pre-commit").exists())
        self.assertFalse((self.team / ".git/hooks/pre-commit").exists())

    def test_pre_commit_existente_nao_e_tocado(self):
        self.write(".git/hooks/pre-commit", "#!/bin/sh\necho da-equipe\n")
        _, out = self.run_acoplar()
        self.assertEqual(self.read(".git/hooks/pre-commit"), "#!/bin/sh\necho da-equipe\n")
        self.assertIn("já tem um", out)
        self.run_acoplar("--remover")
        self.assertEqual(self.read(".git/hooks/pre-commit"), "#!/bin/sh\necho da-equipe\n")

    def test_skill_da_equipe_com_mesmo_nome_nao_e_sobrescrita(self):
        self.write(".claude/skills/mudanca/SKILL.md", "skill da equipe, não versionada\n")
        _, out = self.run_acoplar()
        self.assertEqual(self.read(".claude/skills/mudanca/SKILL.md"), "skill da equipe, não versionada\n")
        self.assertIn("/mudanca não instalada", out)

    def test_recusa_claude_local_versionado(self):
        self.write("CLAUDE.local.md", "da equipe\n")
        self.commit()
        code, out = self.run_acoplar()
        self.assertEqual(code, 1)
        self.assertIn("versionado pela equipe", out)
        self.assertFalse((self.team / ".claude").exists())

    def test_recusa_phoenix_que_nao_e_repo_proprio(self):
        shutil.rmtree(self.phoenix / ".git")
        code, out = self.run_acoplar()
        self.assertEqual(code, 1)
        self.assertIn("repositório git próprio", out)


if __name__ == "__main__":
    unittest.main()
