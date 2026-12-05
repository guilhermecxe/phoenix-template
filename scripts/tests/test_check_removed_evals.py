"""Testes da checagem de evals apagados. Só biblioteca padrão; cria repositórios git temporários."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "check_removed_evals.py"
SPEC = "# Agenda\n- B1: oferece horários\n- B2: confirma\n"


class TestRemovedEvals(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "t@t")
        self.git("config", "user.name", "t")
        self.write("spec/agenda.md", SPEC)
        self.write("evals/agenda/b1.test", "covers: B1")
        self.write("evals/agenda/b2.test", "covers: B2")
        self.commit("init")

    def tearDown(self):
        self._tmp.cleanup()

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.root, capture_output=True, text=True, check=True).stdout

    def write(self, rel, content):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def commit(self, msg):
        self.git("add", "-A")
        self.git("commit", "-qm", msg)

    def run_check(self, base=None):
        env = {**os.environ, "PHOENIX_ROOT": str(self.root)}
        env.pop("PHOENIX_BASE", None)
        if base:
            env["PHOENIX_BASE"] = base
        result = subprocess.run([sys.executable, str(SCRIPT)], env=env, capture_output=True, text=True)
        return result.returncode, result.stdout

    def remove_b2_from_spec(self):
        self.write("spec/agenda.md", "# Agenda\n- B1: oferece horários\n## Removidos\n- ~~B2~~ saiu de escopo\n")

    def test_sem_mudancas_passa(self):
        self.assertEqual(self.run_check()[0], 0)

    def test_apagar_eval_nao_commitado_sem_spec_falha(self):
        (self.root / "evals/agenda/b2.test").unlink()
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("evals/agenda/b2.test", out)

    def test_apagar_eval_com_item_removido_passa(self):
        (self.root / "evals/agenda/b2.test").unlink()
        self.remove_b2_from_spec()
        self.assertEqual(self.run_check()[0], 0)

    def test_ultimo_commit_apagou_eval_sem_spec_falha(self):
        (self.root / "evals/agenda/b2.test").unlink()
        self.commit("apaga eval")
        self.assertEqual(self.run_check()[0], 1)

    def test_mover_eval_nao_conta_como_apagar(self):
        self.git("mv", "evals/agenda/b2.test", "evals/agenda/confirmacao.test")
        self.assertEqual(self.run_check()[0], 0)

    def test_base_do_ci_cobre_varios_commits(self):
        base = self.git("rev-parse", "HEAD").strip()
        (self.root / "evals/agenda/b2.test").unlink()
        self.commit("apaga eval")
        self.write("README", "outro commit depois")
        self.commit("outro")
        self.assertEqual(self.run_check()[0], 0)  # só o último commit: não vê a remoção
        self.assertEqual(self.run_check(base=base)[0], 1)  # desde a base do push: vê

    def test_base_nula_de_branch_nova_cai_no_ultimo_commit(self):
        (self.root / "evals/agenda/b2.test").unlink()
        self.remove_b2_from_spec()
        self.commit("remove B2 corretamente")
        self.assertEqual(self.run_check(base="0" * 40)[0], 0)


if __name__ == "__main__":
    unittest.main()
