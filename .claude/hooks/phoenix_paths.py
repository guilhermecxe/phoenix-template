"""Caminhos usados pelos hooks: raiz do projeto, arquivos protegidos e pasta de estado local."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

# Relativos à raiz do projeto: a fonte da verdade e as regras do processo.
PROTECTED = (
    "spec/",
    "evals/",
    "decisions/",
    "scripts/",
    ".github/",
    ".githooks/",
    ".claude/hooks/",
    ".claude/settings.json",
    ".claude/skills/",
    "CLAUDE.md",
)

STATE_DIR = ".phoenix-state"


@dataclass(frozen=True)
class Paths:
    phoenix_root: Path  # onde ficam spec/, evals/, decisions/, scripts/ (a raiz do repositório)
    project_root: Path  # onde o Claude Code está trabalhando

    @property
    def prefix(self) -> str:
        """Caminho da raiz Phoenix relativo ao projeto ("" quando são a mesma pasta)."""
        try:
            rel = self.phoenix_root.relative_to(self.project_root).as_posix()
        except ValueError:
            return ""
        return "" if rel == "." else rel.rstrip("/") + "/"

    @property
    def protected(self) -> tuple[str, ...]:
        """Caminhos protegidos, relativos ao projeto."""
        return tuple(self.prefix + p for p in PROTECTED)

    @property
    def state_dir(self) -> Path:
        return self.phoenix_root / STATE_DIR


def resolve(data: dict) -> Paths:
    phoenix_root = Path(__file__).resolve().parents[2]
    project_root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or phoenix_root).resolve()
    return Paths(phoenix_root=phoenix_root, project_root=project_root)
