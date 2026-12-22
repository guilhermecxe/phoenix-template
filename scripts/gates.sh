#!/usr/bin/env bash
# Gates de qualidade: tudo que precisa estar verde para uma mudança ser aceita.
# Usado pelo hook Stop do Claude Code, pelo git pre-commit e pelo CI.
#
#   scripts/gates.sh          completo
#   scripts/gates.sh --fast   modo rápido (hooks e pre-commit): exporta PHOENIX_FAST=1 para os gates do projeto,
#                             que podem pular etapas lentas (ex.: evals que chamam LLM)
#
# Gates fixos (independentes de linguagem):
#   spec-coverage   todo item da spec tem eval; nenhum eval aponta para ID inexistente
#   removed-evals   eval apagado exige item marcado como removido (~~ID~~) na spec
#   phoenix-tools   testes dos próprios verificadores e hooks. Só roda quando scripts/ ou .claude/hooks/
#                   têm alterações não commitadas, no CI (CI=true) ou com PHOENIX_TOOLS=1; senão, é pulado
# Gates do projeto (dependem da linguagem/stack): cada scripts/gates.d/*.sh, em ordem alfabética.
#   Configure com a skill /iniciar ou veja scripts/gates.d/README.md.
#
# Modos:
#   completo   spec/evals/decisões na raiz do próprio projeto (PHOENIX_PROJECT = PHOENIX_ROOT)
#   overlay    existe o arquivo "overlay" na raiz Phoenix: ela é a pasta .phoenix/ dentro de um
#              projeto de equipe (PHOENIX_PROJECT = pasta-mãe). Sem o projeto em volta (ex.: CI do
#              repositório privado), só os gates fixos rodam.
#
# Variáveis exportadas para os gates do projeto (que rodam com cwd = PHOENIX_PROJECT):
#   PHOENIX_ROOT, PHOENIX_PROJECT, PHOENIX_EVALS (caminhos absolutos), PHOENIX_MODE, PHOENIX_FAST

set -u
cd "$(dirname "$0")/.."

# Saída em UTF-8 também no Windows (onde o padrão do Python é cp1252).
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8
export PHOENIX_FAST=0
[ "${1:-}" = "--fast" ] && PHOENIX_FAST=1

export PHOENIX_ROOT="$PWD"
export PHOENIX_EVALS="$PHOENIX_ROOT/evals"
export PHOENIX_MODE=completo
export PHOENIX_PROJECT="$PHOENIX_ROOT"
RUN_PROJECT_GATES=1
if [ -f "$PHOENIX_ROOT/overlay" ]; then
  PHOENIX_MODE=overlay
  PHOENIX_PROJECT="$(cd "$PHOENIX_ROOT/.." && pwd)"
  if ! git -C "$PHOENIX_PROJECT" rev-parse --is-inside-work-tree >/dev/null 2>&1 \
     || [ "$(git -C "$PHOENIX_PROJECT" rev-parse --show-toplevel 2>/dev/null)" = "$(git -C "$PHOENIX_ROOT" rev-parse --show-toplevel 2>/dev/null)" ]; then
    RUN_PROJECT_GATES=0
  fi
fi

PY=python3
# No Windows, "python3" pode ser só o atalho da Microsoft Store: existe no PATH, mas não executa Python.
# Por isso testa se ele roda, e não só se existe.
"$PY" -c "" </dev/null >/dev/null 2>&1 || PY=python

FAILED=()

step() {
  local name="$1"; shift
  echo "── $name"
  if ! "$@"; then
    FAILED+=("$name")
  fi
}

step "spec-coverage" "$PY" scripts/check_spec_coverage.py
step "removed-evals" "$PY" scripts/check_removed_evals.py
# Os testes das ferramentas só pegam algo quando as ferramentas mudam. No dia a dia de um projeto,
# rodá-los a cada commit e a cada fim de sessão só custa tempo.
tools_changed() {
  git rev-parse --is-inside-work-tree >/dev/null 2>&1 || return 0  # sem git: roda por segurança
  [ -n "$(git status --porcelain --untracked-files=all -- scripts .claude/hooks 2>/dev/null)" ]
}
if [ "${PHOENIX_TOOLS:-0}" = "1" ] || [ "${CI:-}" = "true" ] || tools_changed; then
  step "phoenix-tools" "$PY" -m unittest discover -q -s scripts/tests 2>&1
else
  echo "── phoenix-tools"
  echo "pulado: scripts/ e .claude/hooks/ sem alterações (PHOENIX_TOOLS=1 força)"
fi

shopt -s nullglob
project_gates=(scripts/gates.d/*.sh)
shopt -u nullglob

if [ $RUN_PROJECT_GATES -eq 0 ]; then
  echo "── gates do projeto"
  echo "aviso: modo overlay sem o projeto em volta (ex.: CI do repositório privado); só os gates fixos rodaram."
  project_gates=()
elif [ ${#project_gates[@]} -eq 0 ]; then
  modules=$(find spec -maxdepth 1 -name '*.md' ! -name '_*' 2>/dev/null | wc -l)
  echo "── gates do projeto"
  if [ "$modules" -gt 0 ]; then
    echo "ERRO: existem specs, mas nenhum gate em scripts/gates.d/ executa os evals. Rode /iniciar."
    FAILED+=("gates.d")
  else
    echo "aviso: nenhum gate de projeto configurado ainda (rode /iniciar)."
  fi
fi

for gate in ${project_gates[@]+"${project_gates[@]}"}; do
  step "$(basename "$gate" .sh)" bash -c 'cd "$PHOENIX_PROJECT" && bash "$1"' _ "$PHOENIX_ROOT/$gate"
done

echo
if [ ${#FAILED[@]} -gt 0 ]; then
  echo "GATES FALHARAM: ${FAILED[*]}"
  exit 1
fi
echo "GATES OK ($PHOENIX_MODE)"
