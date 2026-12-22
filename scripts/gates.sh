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
# Variáveis exportadas para os gates do projeto (que rodam com cwd = raiz do projeto):
#   PHOENIX_ROOT, PHOENIX_EVALS (caminhos absolutos), PHOENIX_FAST

set -u
cd "$(dirname "$0")/.."

# Saída em UTF-8 também no Windows (onde o padrão do Python é cp1252).
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8
export PHOENIX_FAST=0
[ "${1:-}" = "--fast" ] && PHOENIX_FAST=1

export PHOENIX_ROOT="$PWD"
export PHOENIX_EVALS="$PHOENIX_ROOT/evals"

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

if [ ${#project_gates[@]} -eq 0 ]; then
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
  step "$(basename "$gate" .sh)" bash "$gate"
done

echo
if [ ${#FAILED[@]} -gt 0 ]; then
  echo "GATES FALHARAM: ${FAILED[*]}"
  exit 1
fi
echo "GATES OK"
