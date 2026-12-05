#!/usr/bin/env python3
"""Bloqueia eval apagado sem item correspondente marcado como removido na spec.

Apagar um eval é retirar uma garantia. Só é aceito quando a mesma mudança marca
algum item como removido na spec ("- ~~B3~~ motivo"). Só biblioteca padrão.

O que é comparado:
  PHOENIX_BASE=<ref>        mudanças desde <ref> (CI: o commit anterior ao push)
  alterações não commitadas  working tree + index contra HEAD (hooks e pre-commit)
  repositório limpo          o último commit contra o anterior

Uso: python3 scripts/check_removed_evals.py
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(os.environ.get("PHOENIX_ROOT") or Path(__file__).resolve().parent.parent)
REMOVED_LINE = re.compile(r"^\+\s*[-*]\s+~~\s*[A-Z]{1,3}\d+\s*~~", re.MULTILINE)
NULL_SHA = re.compile(r"^0+$")


def git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def ref_exists(ref: str) -> bool:
    return git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}").returncode == 0


def diff_args() -> tuple[list[str], str] | None:
    base = os.environ.get("PHOENIX_BASE", "").strip()
    if base and not NULL_SHA.match(base) and ref_exists(base):
        return [base], f"desde {base[:12]}"
    if not ref_exists("HEAD"):
        return None
    dirty = git("status", "--porcelain", "--untracked-files=no").stdout.strip()
    if dirty:
        return ["HEAD"], "alterações não commitadas"
    if ref_exists("HEAD~1"):
        return ["HEAD~1", "HEAD"], "último commit"
    return None


def main() -> int:
    if git("rev-parse", "--is-inside-work-tree").returncode != 0:
        print("removed-evals: fora de um repositório git, nada a verificar")
        return 0
    args = diff_args()
    if args is None:
        print("removed-evals: sem histórico para comparar")
        return 0
    refs, label = args

    deleted = git("diff", "--name-only", "--diff-filter=D", *refs, "--", "evals").stdout.split()
    if not deleted:
        print(f"removed-evals: nenhum eval apagado ({label})")
        return 0

    spec_diff = git("diff", *refs, "--", "spec").stdout
    if REMOVED_LINE.search(spec_diff):
        print(f"removed-evals: {len(deleted)} eval(s) apagado(s) com item removido na spec ({label})")
        return 0

    print(f"ERRO: eval(s) apagado(s) sem nenhum item marcado como removido na spec ({label}):")
    for path in deleted:
        print(f"  - {path}")
    print("Se a garantia deixou de valer, mova o item para '## Removidos' como '- ~~ID~~ motivo'.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
