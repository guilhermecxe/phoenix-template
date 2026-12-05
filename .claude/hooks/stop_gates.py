#!/usr/bin/env python3
"""Hook Stop: não deixa o Claude encerrar a tarefa com gates vermelhos.

- Só roda se houver alterações não commitadas no repositório.
- Pula quando .phoenix/fase contém "aguardando-revisao" (evals novos devem
  estar vermelhos enquanto você revisa a spec — passo 5 do /mudanca).
- Depois de 3 bloqueios seguidos na mesma sessão, libera e avisa, para não
  prender o Claude num loop sem saída.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

MAX_BLOCKS = 3
IGNORED = (".phoenix/",)
TAIL_LINES = 60


def changed_files(root: Path) -> list[str]:
    try:
        out = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=all"],
            cwd=root, capture_output=True, check=True, encoding="utf-8", errors="replace",
        ).stdout
    except (subprocess.CalledProcessError, FileNotFoundError):
        return ["?"]  # sem git: roda os gates por segurança
    files = []
    for line in out.splitlines():
        path = line[3:].split(" -> ")[-1].strip('"')
        if not path.startswith(IGNORED):
            files.append(path)
    return files


def main() -> int:
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace"))
    except json.JSONDecodeError:
        data = {}
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or ".")
    session = data.get("session_id", "default")
    state_dir = root / ".phoenix"
    counter = state_dir / f"stop-blocks-{session}"

    fase = state_dir / "fase"
    if fase.exists() and fase.read_text(encoding="utf-8").strip() == "aguardando-revisao":
        return 0

    if not changed_files(root):
        counter.unlink(missing_ok=True)
        return 0

    result = subprocess.run(
        ["bash", "scripts/gates.sh", "--fast"],
        cwd=root, capture_output=True, timeout=600,
        encoding="utf-8", errors="replace", env={**os.environ, "PYTHONUTF8": "1"},
    )
    if result.returncode == 0:
        counter.unlink(missing_ok=True)
        return 0

    blocks = int(counter.read_text()) if counter.exists() else 0
    noise = ("aviso:", " KEPT", "All checks passed")
    lines = [ln for ln in (result.stdout + result.stderr).splitlines() if not any(n in ln for n in noise)]
    tail = "\n".join(lines[-TAIL_LINES:])

    if blocks >= MAX_BLOCKS:
        counter.unlink(missing_ok=True)
        print(json.dumps({
            "systemMessage": f"[phoenix] Gates ainda vermelhos após {MAX_BLOCKS} tentativas. "
                             "Liberando para você decidir. Rode scripts/gates.sh para ver os detalhes.",
        }))
        return 0

    state_dir.mkdir(exist_ok=True)
    counter.write_text(str(blocks + 1))
    print(json.dumps({
        "decision": "block",
        "reason": (
            f"[phoenix] Gates vermelhos (tentativa {blocks + 1}/{MAX_BLOCKS}). Corrija a IMPLEMENTAÇÃO "
            "até tudo passar. Não altere spec/ nem evals/ para fazer passar — se um eval parecer "
            "errado, pare e pergunte ao usuário.\n\n" + tail
        ),
    }))
    return 0


if __name__ == "__main__":
    sys.exit(main())
