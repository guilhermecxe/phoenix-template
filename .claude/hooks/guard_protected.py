#!/usr/bin/env python3
"""Hook PreToolUse: pede aprovação humana antes de alterar a fonte da verdade.

Arquivos protegidos (spec, evals, decisões e as próprias regras do processo)
só mudam com o "sim" do usuário no prompt de permissão. A implementação e os unit tests
ficam livres — são descartáveis.

Funciona nos dois modos (completo e overlay); os caminhos protegidos vêm de phoenix_paths.py.
Limitação: a checagem de Bash é heurística. A barreira final é o pre-commit + CI.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from phoenix_paths import resolve  # noqa: E402

# Comandos de shell que escrevem, movem ou apagam arquivos.
WRITE_OPS = re.compile(
    r"(\btee\b|\bsed\s+-i|\bperl\s+-[a-z]*i|\bmv\b|\brm\b|\bcp\b|\btruncate\b|\bunlink\b|"
    r"\bgit\s+(checkout|restore|rm|mv|reset)\b|\bpython3?\s+-c\b|\bpatch\b|\bdd\b|\bln\b)"
)
# Redirecionamento para arquivo (ignora 2>&1 e similares).
REDIRECT = re.compile(r"(?<![0-9&])>{1,2}\s*(?!&)([^\s;&|]+)|[0-9]>{1,2}\s*(?!&)([^\s;&|]+)")
SEGMENT_SPLIT = re.compile(r"&&|\|\||;|\||\n")


def relative(path_str: str, root: Path) -> str | None:
    path = Path(path_str)
    if not path.is_absolute():
        path = root / path
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return None


def is_protected(rel: str, protected: tuple[str, ...]) -> bool:
    return any(rel == p.rstrip("/") or rel.startswith(p) for p in protected)


def bash_hits(command: str, root: Path, protected: tuple[str, ...]) -> list[str]:
    """Arquivos/pastas protegidos que o comando parece alterar."""
    hits: set[str] = set()
    for m in REDIRECT.finditer(command):
        target = m.group(1) or m.group(2)
        rel = relative(target.strip("'\""), root)
        if rel and is_protected(rel, protected):
            hits.add(rel)
    for segment in SEGMENT_SPLIT.split(command):
        if WRITE_OPS.search(segment):
            hits.update(p for p in protected if p.rstrip("/") in segment)
    return sorted(hits)


def ask(reason: str) -> None:
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "ask",
                    "permissionDecisionReason": reason,
                }
            },
        )
    )


def main() -> int:
    try:
        # Lê bytes e decodifica como UTF-8: no Windows o stdin padrão usa cp1252.
        data = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace"))
    except json.JSONDecodeError:
        return 0
    paths = resolve(data)
    root, protected = paths.project_root, paths.protected
    tool = data.get("tool_name", "")
    tool_input = data.get("tool_input") or {}

    if tool in {"Write", "Edit", "MultiEdit", "NotebookEdit"}:
        target = tool_input.get("file_path") or tool_input.get("notebook_path")
        if not target:
            return 0
        rel = relative(target, root)
        if rel and is_protected(rel, protected):
            ask(
                f"[phoenix] {rel} é fonte da verdade (spec/evals/decisões/regras). "
                "Aprove só se esta alteração fizer parte de uma mudança que você revisou."
            )
        return 0

    if tool == "Bash":
        hits = bash_hits(tool_input.get("command", ""), root, protected)
        if hits:
            ask(
                f"[phoenix] Comando pode alterar arquivos protegidos ({', '.join(hits)}). "
                "Confirme que é intencional."
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
