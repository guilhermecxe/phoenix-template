# Gates do projeto

Cada arquivo `*.sh` desta pasta é um gate. Roda com `bash`, em ordem alfabética, com o diretório atual
na raiz do **projeto**.
Código de saída diferente de 0 = gate vermelho.

Variáveis disponíveis:
- `PHOENIX_EVALS`: caminho absoluto da pasta de evals.
- `PHOENIX_ROOT`: caminho absoluto da raiz do projeto.
- `PHOENIX_FAST=1` quando chamado por hooks/pre-commit: pule etapas lentas ou caras (ex.: evals com LLM).
- Prefixe com números para ordenar: `10-lint.sh`, `20-unit.sh`, `30-evals.sh`, `40-arquitetura.sh`.
- Arquivos que não terminam em `.sh` (como os `.example`) são ignorados.

O mínimo obrigatório é **um gate que execute os evals**. Lint, unit tests e regras de arquitetura
são opcionais e dependem do projeto. A skill `/iniciar` gera estes scripts para a sua stack.

## Exemplos

Python (pytest):
```bash
# 30-evals.sh
export PYTHONDONTWRITEBYTECODE=1          # não deixa __pycache__ no código
args=(-q -p no:cacheprovider "$PHOENIX_EVALS")
[ "$PHOENIX_FAST" = "1" ] && args+=(-m "not llm")
uv run pytest "${args[@]}"; code=$?
[ $code -eq 5 ] && exit 0                 # 5 = nenhum eval ainda: não é falha
exit $code
```

TypeScript (vitest):
```bash
# 30-evals.sh
npx vitest run --dir "$PHOENIX_EVALS"
```

Node (test runner nativo):
```bash
# 30-evals.sh
node --test "$PHOENIX_EVALS/**/*.test.mjs"
```

Go:
```bash
# 30-evals.sh
go test ./evals/...
```

Rust (evals como testes de integração em `tests/` apontando para `evals/`, ou um crate próprio):
```bash
# 30-evals.sh
cargo test --test evals
```

Regras de arquitetura (só se o projeto tiver uma — descreva em `spec/arquitetura.md` com IDs):
- Python: `import-linter` · TS/JS: `dependency-cruiser` · Java/Kotlin: `ArchUnit` · Go: `go-arch-lint`
- Coloque a configuração dentro de `evals/arquitetura/` com um comentário `covers: A1, A2` — ela é prova
  da spec, então fica protegida como qualquer eval.
