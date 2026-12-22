"""Copia só os arquivos do Phoenix para um repositório de teste.

Os testes dos hooks e do instalador precisam de um projeto descartável. Copiar a raiz inteira levaria
junto o código e os artefatos do projeto real (target/, node_modules/, .venv/, dados), o que deixa a
etapa phoenix-tools lenta — e rodaria os evals e gates do projeto dentro do teste. Por isso, só entra
na cópia o que pertence ao processo: scripts, hooks, skills, regras e modelos.
"""

from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Arquivos e pastas do processo Phoenix (os que não existirem são ignorados).
PHOENIX_FILES = (
    "scripts/gates.sh",
    "scripts/check_spec_coverage.py",
    "scripts/check_removed_evals.py",
    "scripts/acoplar.py",
    "scripts/gates.d/README.md",
    ".claude/hooks",
    ".claude/settings.json",
    ".claude/skills",
    ".githooks",
    ".gitattributes",
    ".gitignore",
    ".gitmessage",
    "CLAUDE.md",
    "CLAUDE.overlay.md",
    "spec/_template.md",
    "decisions/_template.md",
    "evals/_roteiro-manual.md",
)


def copy_phoenix(dest: Path, root: Path = ROOT) -> Path:
    """Cria em dest um projeto mínimo com o processo Phoenix, sem specs, evals nem gates do projeto."""
    ignore = shutil.ignore_patterns("__pycache__")
    for rel in PHOENIX_FILES:
        src = root / rel
        if src.is_dir():
            shutil.copytree(src, dest / rel, ignore=ignore)
        elif src.is_file():
            (dest / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest / rel)
    for folder in ("spec", "evals", "decisions", "scripts/gates.d", "scripts/tests"):
        (dest / folder).mkdir(parents=True, exist_ok=True)
    return dest
