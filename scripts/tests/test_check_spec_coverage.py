"""Testes do verificador spec × evals. Só biblioteca padrão.

Rodar: python3 -m unittest discover -s scripts/tests
"""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from check_spec_coverage import check  # noqa: E402

SPEC = """# Agenda
## Comportamentos
- B1: oferece até 3 horários
- **B2**: só reserva com confirmação
## Invariantes
- I1: nunca dois no mesmo slot
## Qualidade
- Q1: p95 < 2s <!-- sem-eval: medido em produção -->
## Removidos
- ~~B3~~ lista de espera saiu de escopo
## Referências
- Decisões: [[0007]]
"""

PY = '@pytest.mark.covers("B1")\ndef test_b1(): ...\n@pytest.mark.covers("B2", "I1")\ndef test_b2(): ...\n'


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.write("spec/agenda.md", SPEC)
        self.write("spec/_template.md", "- B1: ignorado")
        self.write("evals/agenda/test_a.py", PY)
        self.write("decisions/0007-confirmacao.md", "# 0007")

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, rel, content):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def errors(self):
        return check(self.root)[0]

    def assertError(self, fragment):
        errs = self.errors()
        self.assertTrue(any(fragment in e for e in errs), f"'{fragment}' não encontrado em {errs}")


class TestRegras(Base):
    def test_coberto_passa_com_aviso_de_sem_eval(self):
        errors, warnings, stats = check(self.root)
        self.assertEqual(errors, [])
        self.assertEqual(len(warnings), 1)
        self.assertIn("Q1", warnings[0])
        self.assertEqual(stats, {"specs": 1, "itens": 4, "cobertos": 3})

    def test_item_sem_eval(self):
        self.write("evals/agenda/test_a.py", PY.replace('"B2", "I1"', '"B2"'))
        self.assertError("I1 não é coberto")

    def test_referencia_orfa(self):
        self.write("evals/agenda/test_b.py", '@covers("B9")\n')
        self.assertError("B9, que não existe")

    def test_referencia_a_removido(self):
        self.write("evals/agenda/test_b.py", "// covers: B3\n")
        self.assertError("B3, que foi removido")

    def test_id_reutilizado(self):
        self.write("spec/agenda.md", SPEC.replace("## Invariantes", "- B3: de novo\n## Invariantes"))
        self.assertError("B3 reutilizado")

    def test_id_duplicado(self):
        self.write("spec/agenda.md", SPEC.replace("## Invariantes", "- B1: de novo\n## Invariantes"))
        self.assertError("ID duplicado B1")

    def test_adr_inexistente(self):
        (self.root / "decisions/0007-confirmacao.md").unlink()
        self.assertError("[[0007]]")

    def test_eval_na_raiz_exige_modulo(self):
        self.write("evals/solto.test.ts", "// covers: B1\n")
        self.assertError("fora de evals/<modulo>/")

    def test_spec_de_modulo_inexistente(self):
        self.write("evals/agenda/x.go", "// covers: pagamento:B1\n")
        self.assertError("spec/pagamento.md não existe")


class TestSintaxesPorLinguagem(Base):
    def setUp(self):
        super().setUp()
        self.write("evals/agenda/test_a.py", '@pytest.mark.covers("B1")\n')  # B2 e I1 descobertos

    def assertCobre(self):
        self.assertEqual(self.errors(), [])

    def test_typescript_comentario(self):
        self.write("evals/agenda/agenda.test.ts", 'test("reserva", () => {}) // covers: B2, I1\n')
        self.assertCobre()

    def test_go_comentario(self):
        self.write("evals/agenda/agenda_test.go", "// covers: B2\n// covers: I1\nfunc TestX(t *testing.T) {}\n")
        self.assertCobre()

    def test_rust_atributo_e_chamada(self):
        self.write("evals/agenda/agenda.rs", '#[test] // covers: B2\nfn x() { covers("I1"); }\n')
        self.assertCobre()

    def test_yaml_inline_e_json(self):
        self.write("evals/agenda/golden/conversas.yaml", "- id: caso\n  cobre: [B2]\n")
        self.write("evals/agenda/golden/casos.json", '[{"id": "x", "covers": ["I1"]}]\n')
        self.assertCobre()

    def test_shell_e_sql(self):
        self.write("evals/agenda/smoke.sh", "# covers: B2\n")
        self.write("evals/agenda/regra.sql", "-- covers: I1\n")
        self.assertCobre()

    def test_texto_comum_apos_ids_nao_gera_ruido(self):
        self.write("evals/agenda/x.ts", "// covers: B2, I1 — reserva e unicidade\n")
        self.assertCobre()

    def test_referencia_cruzada(self):
        self.write("spec/pagamento.md", "- B1: cobra\n")
        self.write("evals/agenda/x.ts", "// covers: B2, I1, pagamento:B1\n")
        self.assertCobre()

    def test_ignora_readme_com_exemplos(self):
        self.write("evals/README.md", "Exemplo: // covers: B99")
        self.write("evals/agenda/x.ts", "// covers: B2, I1\n")
        self.assertCobre()

    def test_ignora_node_modules(self):
        self.write("evals/agenda/node_modules/lib/x.js", "// covers: B99\n")
        self.write("evals/agenda/x.ts", "// covers: B2, I1\n")
        self.assertCobre()


if __name__ == "__main__":
    unittest.main()
