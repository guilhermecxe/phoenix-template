"""Testes de quando o gates.sh roda a etapa phoenix-tools."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _skeleton import ROOT, copy_phoenix  # noqa: E402

sys.path.insert(0, str(ROOT / ".claude/hooks"))
from stop_gates import find_bash  # noqa: E402  — no Windows, o bash do Git (nunca o do WSL)


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout


class TestEtapaPhoenixTools(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = copy_phoenix(Path(self._tmp.name) / "projeto")
        # Um teste trivial no lugar dos testes reais das ferramentas (evita recursão e mantém rápido).
        (self.repo / "scripts/tests/test_ok.py").write_text(
            "import unittest\n\nclass T(unittest.TestCase):\n    def test_ok(self):\n        pass\n", encoding="utf-8")
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "-c", "user.email=t@t", "-c", "user.name=t", "add", "-A")
        git(self.repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "init")

    def tearDown(self):
        self._tmp.cleanup()

    def gates(self, **env):
        base = {k: v for k, v in os.environ.items() if k not in ("CI", "PHOENIX_TOOLS")}
        bash = find_bash()
        if bash is None:
            self.skipTest("bash do Git for Windows não encontrado")
        result = subprocess.run([bash, "scripts/gates.sh", "--fast"], cwd=self.repo, capture_output=True,
                                text=True, env={**base, **env}, timeout=120)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def assertRan(self, out):
        self.assertNotIn("pulado:", out)
        self.assertIn("── phoenix-tools", out)

    def test_pulado_sem_mudancas_nas_ferramentas(self):
        self.assertIn("pulado: scripts/ e .claude/hooks/ sem alterações", self.gates())

    def test_pulado_com_mudancas_so_no_codigo_do_projeto(self):
        (self.repo / "app.py").write_text("print(1)\n", encoding="utf-8")
        self.assertIn("pulado:", self.gates())

    def test_roda_quando_um_script_muda(self):
        with open(self.repo / "scripts/check_spec_coverage.py", "a", encoding="utf-8") as f:
            f.write("\n# ajuste\n")
        self.assertRan(self.gates())

    def test_roda_quando_um_hook_novo_aparece(self):
        (self.repo / ".claude/hooks/novo.py").write_text("# novo hook\n", encoding="utf-8")
        self.assertRan(self.gates())

    def test_phoenix_tools_1_forca(self):
        self.assertRan(self.gates(PHOENIX_TOOLS="1"))

    def test_ci_forca(self):
        self.assertRan(self.gates(CI="true"))

    def test_python3_que_nao_executa_cai_para_python(self):
        # Simula o atalho da Microsoft Store: um "python3" no PATH que só sai com erro.
        fakebin = Path(self._tmp.name) / "bin"
        fakebin.mkdir()
        if os.name == "nt":
            (fakebin / "python3.cmd").write_text("@exit /b 9009\r\n", encoding="utf-8")
            (fakebin / "python.cmd").write_text(f'@"{sys.executable}" %*\r\n', encoding="utf-8")
        else:
            (fakebin / "python3").write_text("#!/bin/sh\necho 'Python não encontrado' >&2\nexit 9\n",
                                             encoding="utf-8")
            (fakebin / "python3").chmod(0o755)
            (fakebin / "python").symlink_to(sys.executable)
        out = self.gates(PATH=str(fakebin) + os.pathsep + os.environ["PATH"], PHOENIX_TOOLS="1")
        self.assertIn("GATES OK", out)
        self.assertRan(out)


if __name__ == "__main__":
    unittest.main()
