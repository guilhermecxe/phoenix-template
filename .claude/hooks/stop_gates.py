#!/usr/bin/env python3
"""Hook Stop: não deixa o Claude encerrar a tarefa com gates vermelhos.

- Só roda para sessões que alteraram arquivos (marcadas por track_changes.py) e se ainda houver
  alterações não commitadas (no overlay: no repo da equipe ou no .phoenix/). Uma sessão que só conversou
  ou leu termina normalmente, mesmo que outra sessão tenha deixado mudanças pendentes.
- Pula quando .phoenix-state/fase contém "aguardando-revisao" (evals novos devem
  estar vermelhos enquanto você revisa a spec — Fase D do /mudanca).
- Depois de 3 bloqueios seguidos na mesma sessão, libera e avisa, para não
  prender o Claude num loop sem saída.
- No Windows, usa o bash do Git for Windows pelo caminho completo: um "bash" sem caminho abriria o do
  WSL (C:\\Windows\\System32\\bash.exe), que não consegue rodar o gates.sh. PHOENIX_BASH sobrepõe a escolha.
- Se os gates nem conseguirem rodar (bash ausente, script não encontrado), avisa e libera: isso não é
  "gate vermelho", e pedir ao Claude para corrigir o código não resolveria.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from phoenix_paths import STATE_DIR, resolve  # noqa: E402

MAX_BLOCKS = 3
TAIL_LINES = 60
IGNORED = (f"{STATE_DIR}/", ".phoenix/")  # estado local; ".phoenix/" cobre o overlay e o estado antigo


def find_bash(system: str = os.name, which=shutil.which, env=os.environ) -> str | None:
    """Caminho do bash que roda o gates.sh. No Windows, o do Git for Windows; None se não achar."""
    if env.get("PHOENIX_BASH"):
        return env["PHOENIX_BASH"]
    if system != "nt":
        return which("bash") or "bash"
    # O git.exe do PATH fica em <Git>/cmd, <Git>/bin ou <Git>/mingw64/bin; o bash, em <Git>/bin ou <Git>/usr/bin.
    git = which("git")
    if git:
        start = Path(git).resolve().parent
        for base in [start, *start.parents][:4]:
            for rel in ("bin/bash.exe", "usr/bin/bash.exe"):
                if (base / rel).is_file():
                    return str(base / rel)
    for root in (env.get("ProgramW6432"), env.get("ProgramFiles"), env.get("LOCALAPPDATA") and
                 str(Path(env["LOCALAPPDATA"]) / "Programs")):
        if root and (Path(root) / "Git/bin/bash.exe").is_file():
            return str(Path(root) / "Git/bin/bash.exe")
    return None


def allow_with_warning(message: str) -> int:
    print(json.dumps({"systemMessage": f"[phoenix] {message}"}))
    return 0


def changed_files(repo: Path) -> list[str]:
    try:
        out = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=all"],
            cwd=repo, capture_output=True, check=True, encoding="utf-8", errors="replace",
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
    paths = resolve(data)
    session = data.get("session_id", "default")
    state_dir = paths.state_dir
    counter = state_dir / f"stop-blocks-{session}"
    marker = state_dir / f"changed-{session}"

    fase = state_dir / "fase"
    if fase.exists() and fase.read_text(encoding="utf-8").strip() == "aguardando-revisao":
        return 0

    if not marker.exists():
        return 0  # esta sessão não alterou nada: não é responsável pelo estado do repositório

    repos = {paths.phoenix_root, paths.project_root}
    if not any(changed_files(repo) for repo in repos):
        counter.unlink(missing_ok=True)
        marker.unlink(missing_ok=True)
        return 0

    bash = find_bash()
    if bash is None:
        return allow_with_warning(
            "Os gates não rodaram: o bash do Git for Windows não foi encontrado. Instale o Git for Windows "
            "ou defina PHOENIX_BASH com o caminho do bash.exe.")
    gates = (paths.phoenix_root / "scripts" / "gates.sh").as_posix()
    try:
        result = subprocess.run(
            [bash, gates, "--fast"],
            cwd=paths.phoenix_root, capture_output=True, timeout=600,
            encoding="utf-8", errors="replace", env={**os.environ, "PYTHONUTF8": "1"},
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return allow_with_warning(f"Os gates não rodaram ({exc}). Rode scripts/gates.sh manualmente.")
    if result.returncode in (126, 127):  # o bash não achou ou não conseguiu executar o script
        detail = (result.stderr or result.stdout).strip().splitlines()[-1:] or ["sem detalhes"]
        return allow_with_warning(
            f"Os gates não rodaram com {bash} (código {result.returncode}: {detail[0]}). "
            "Isso não é gate vermelho; confira o bash usado (PHOENIX_BASH) e os finais de linha dos .sh.")
    if result.returncode == 0:
        counter.unlink(missing_ok=True)
        marker.unlink(missing_ok=True)
        return 0

    blocks = int(counter.read_text()) if counter.exists() else 0
    noise = ("aviso:", " KEPT", "All checks passed")
    lines = [ln for ln in (result.stdout + result.stderr).splitlines() if not any(n in ln for n in noise)]
    tail = "\n".join(lines[-TAIL_LINES:])

    if blocks >= MAX_BLOCKS:
        counter.unlink(missing_ok=True)
        marker.unlink(missing_ok=True)
        print(json.dumps({
            "systemMessage": f"[phoenix] Gates ainda vermelhos após {MAX_BLOCKS} tentativas. "
                             f"Liberando para você decidir. Rode {paths.prefix}scripts/gates.sh para ver os detalhes.",
        }))
        return 0

    state_dir.mkdir(exist_ok=True)
    counter.write_text(str(blocks + 1))
    spec, evals = f"{paths.prefix}spec/", f"{paths.prefix}evals/"
    print(json.dumps({
        "decision": "block",
        "reason": (
            f"[phoenix] Gates vermelhos (tentativa {blocks + 1}/{MAX_BLOCKS}). Corrija a IMPLEMENTAÇÃO "
            f"até tudo passar. Não altere {spec} nem {evals} para fazer passar — se um eval parecer "
            "errado, pare e pergunte ao usuário.\n\n" + tail
        ),
    }))
    return 0


if __name__ == "__main__":
    sys.exit(main())
