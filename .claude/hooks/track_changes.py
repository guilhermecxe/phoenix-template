#!/usr/bin/env python3
"""Marca a sessão do Claude Code que alterou arquivos do projeto.

O hook Stop só cobra os gates de sessões marcadas. Assim, uma sessão que só conversou ou leu
arquivos termina normalmente, mesmo que outra sessão tenha deixado alterações pendentes no repositório.

Eventos tratados (configurados em .claude/settings.json):
  PostToolUse  Write|Edit|MultiEdit|NotebookEdit   arquivo dentro do projeto → marca a sessão
  PreToolUse   Bash                                  guarda uma "impressão digital" do repositório
  PostToolUse / PostToolUseFailure  Bash             se a impressão mudou → marca a sessão

A marca fica em .phoenix-state/changed-<sessão>. O hook Stop a apaga quando os gates ficam verdes.
Este hook nunca bloqueia nada: qualquer erro é ignorado.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from phoenix_paths import STATE_DIR, resolve  # noqa: E402

EDIT_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}


def git(repo: Path, *args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, check=True).stdout


def fingerprint(repos: set[Path]) -> str:
    """Hash do estado não commitado: arquivos alterados, conteúdo das mudanças e arquivos novos."""
    digest = hashlib.sha256()
    for repo in sorted(repos):
        try:
            status = git(repo, "status", "--porcelain=v1", "-z", "--untracked-files=all")
            diff = git(repo, "diff", "HEAD", "--binary")
        except (subprocess.CalledProcessError, FileNotFoundError):
            return "sem-git"
        digest.update(status)
        digest.update(diff)
        # Arquivos novos não aparecem no diff: usa tamanho e data de modificação.
        for entry in status.split(b"\0"):
            if entry.startswith(b"?? "):
                path = repo / entry[3:].decode("utf-8", errors="replace")
                try:
                    st = path.stat()
                    digest.update(f"{path}:{st.st_size}:{st.st_mtime_ns}".encode())
                except OSError:
                    pass
    return digest.hexdigest()


def inside(path_str: str, root: Path) -> bool:
    path = Path(path_str)
    if not path.is_absolute():
        path = root / path
    try:
        rel = path.resolve().relative_to(root.resolve())
    except ValueError:
        return False
    return not rel.as_posix().startswith(f"{STATE_DIR}/")


def main() -> int:
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace"))
    except json.JSONDecodeError:
        return 0
    paths = resolve(data)
    session = data.get("session_id", "default")
    event = data.get("hook_event_name", "")
    tool = data.get("tool_name", "")
    tool_input = data.get("tool_input") or {}
    state = paths.state_dir
    marker = state / f"changed-{session}"
    repos = {paths.phoenix_root, paths.project_root}
    pre = state / f"bash-{session}-{data.get('tool_use_id', 'x')}"

    changed = False
    if tool in EDIT_TOOLS and event == "PostToolUse":
        target = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
        changed = bool(target) and any(inside(target, repo) for repo in repos)
    elif tool == "Bash" and event == "PreToolUse":
        state.mkdir(exist_ok=True)
        pre.write_text(fingerprint(repos), encoding="utf-8")
    elif tool == "Bash" and event in {"PostToolUse", "PostToolUseFailure"}:
        before = pre.read_text(encoding="utf-8") if pre.exists() else None
        pre.unlink(missing_ok=True)
        response = data.get("tool_response")
        reported = isinstance(response, dict) and bool(response.get("bashEditDiff"))
        changed = reported or before is None or before == "sem-git" or before != fingerprint(repos)

    if changed:
        state.mkdir(exist_ok=True)
        marker.touch()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:  # noqa: BLE001 — rastrear nunca pode atrapalhar a sessão
        sys.exit(0)
