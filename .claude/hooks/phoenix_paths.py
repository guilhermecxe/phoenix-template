"""Descobre onde está a raiz Phoenix e em que modo os hooks estão rodando.

Modo completo: os hooks estão em <projeto>/.claude/hooks/ e spec/evals/decisões ficam na raiz do projeto.
Modo overlay:  os hooks estão em <projeto>/.phoenix/.claude/hooks/, existe .phoenix/overlay, e
               spec/evals/decisões ficam em .phoenix/ — um repositório git privado, separado do da equipe.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

# Relativos à raiz Phoenix: a fonte da verdade e as regras do processo.
PHOENIX_PROTECTED = (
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
    "CLAUDE.overlay.md",
    "overlay",
)

# Relativos ao projeto da equipe, só no modo overlay: os arquivos locais que ligam o overlay ao projeto.
OVERLAY_SKILLS = ("iniciar", "mudanca", "extrair-spec", "regenerar")
OVERLAY_PROJECT_PROTECTED = (
    "CLAUDE.local.md",
    ".claude/settings.local.json",
    *(f".claude/skills/{name}/" for name in OVERLAY_SKILLS),
)

STATE_DIR = ".phoenix-state"


@dataclass(frozen=True)
class Paths:
    phoenix_root: Path  # onde ficam spec/, evals/, decisions/, scripts/
    project_root: Path  # onde o Claude Code está trabalhando (o repo da equipe, no overlay)
    overlay: bool

    @property
    def prefix(self) -> str:
        """Caminho da raiz Phoenix relativo ao projeto: "" no modo completo, ".phoenix/" no overlay."""
        try:
            rel = self.phoenix_root.relative_to(self.project_root).as_posix()
        except ValueError:
            return ""
        return "" if rel == "." else rel.rstrip("/") + "/"

    @property
    def protected(self) -> tuple[str, ...]:
        """Caminhos protegidos, relativos ao projeto."""
        paths = tuple(self.prefix + p for p in PHOENIX_PROTECTED)
        return paths + OVERLAY_PROJECT_PROTECTED if self.overlay else paths

    @property
    def state_dir(self) -> Path:
        return self.phoenix_root / STATE_DIR


def resolve(data: dict) -> Paths:
    phoenix_root = Path(__file__).resolve().parents[2]
    project_root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or phoenix_root).resolve()
    overlay = (phoenix_root / "overlay").is_file()
    return Paths(phoenix_root=phoenix_root, project_root=project_root, overlay=overlay)
