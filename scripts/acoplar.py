#!/usr/bin/env python3
"""Acopla (ou desacopla) este repositório Phoenix como overlay pessoal de um projeto de equipe.

Uso, a partir de qualquer pasta:
    git clone <seu-repo-privado-phoenix> <projeto>/.phoenix
    python3 <projeto>/.phoenix/scripts/acoplar.py              # instala
    python3 <projeto>/.phoenix/scripts/acoplar.py --remover    # desfaz tudo que instalou

Nada do que este script faz entra no git da equipe:
  - .git/info/exclude do projeto     ignora .phoenix/, CLAUDE.local.md, settings.local.json e as skills copiadas
  - CLAUDE.local.md                  importa .phoenix/CLAUDE.overlay.md (e AGENTS.md, se a equipe usa só ele)
  - .claude/settings.local.json      hooks de proteção e de gates (mesclados com o que já existir)
  - .claude/skills/<skill>/          cópias das skills Phoenix (marcadas; reinstalar atualiza)
  - pre-commit local                 só se o projeto não usa core.hooksPath nem tem pre-commit próprio
E, no repositório Phoenix: cria o marcador "overlay" e ativa os hooks de git dele.

Só biblioteca padrão. Idempotente: rodar de novo atualiza a instalação.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

SKILLS = ("iniciar", "mudanca", "extrair-spec", "regenerar")
BEGIN, END = "# phoenix-overlay:inicio", "# phoenix-overlay:fim"
MD_BEGIN, MD_END = "<!-- phoenix-overlay:inicio -->", "<!-- phoenix-overlay:fim -->"
SKILL_MARK = ".phoenix-overlay"
HOOK_MARK = "# phoenix-overlay: pre-commit instalado por acoplar.py"
OVERLAY_MARKER_TEXT = """Este repositório Phoenix está em modo overlay: ele vive na pasta {name}/ de um projeto de
equipe e guarda só spec, evals e decisões. O código fica no repositório da equipe.
Criado por scripts/acoplar.py. Commit este arquivo.
"""


class AcoplarError(Exception):
    pass


def git(cwd: Path, *args: str, check: bool = True) -> str:
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    if check and result.returncode != 0:
        raise AcoplarError(f"git {' '.join(args)} falhou em {cwd}: {result.stderr.strip()}")
    return result.stdout.strip()


def toplevel(path: Path) -> Path | None:
    result = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=path, capture_output=True, text=True)
    return Path(result.stdout.strip()).resolve() if result.returncode == 0 else None


def git_path(project: Path, name: str) -> Path:
    path = Path(git(project, "rev-parse", "--git-path", name))
    return path if path.is_absolute() else (project / path)


def tracked(project: Path, rel: str) -> bool:
    return bool(git(project, "ls-files", "--", rel))


def replace_block(text: str, begin: str, end: str, body: str | None) -> str:
    """Substitui (ou remove, se body for None) o bloco entre os marcadores; acrescenta se não existir."""
    lines = text.splitlines()
    if begin in lines and end in lines:
        i, j = lines.index(begin), lines.index(end)
        lines = lines[:i] + lines[j + 1:]
        while lines and lines[-1] == "":
            lines.pop()
    if body is not None:
        if lines:
            lines.append("")
        lines += [begin, *body.splitlines(), end]
    return "\n".join(lines) + ("\n" if lines else "")


def hook_command(name: str, script: str) -> str:
    return f'python3 "$CLAUDE_PROJECT_DIR/{name}/.claude/hooks/{script}"'


def is_our_hook(entry: dict, name: str) -> bool:
    return any(f"/{name}/.claude/hooks/" in h.get("command", "") for h in entry.get("hooks", []))


class Acoplador:
    def __init__(self, phoenix_root: Path):
        self.root = phoenix_root.resolve()
        self.project = self.root.parent
        self.name = self.root.name
        self.notes: list[str] = []

    # ---------- verificações ----------
    def check(self) -> None:
        if toplevel(self.root) != self.root:
            raise AcoplarError(f"{self.root} precisa ser um repositório git próprio (clone do seu repo Phoenix).")
        project_top = toplevel(self.project)
        if project_top != self.project:
            raise AcoplarError(f"{self.project} precisa ser a raiz de um repositório git (o projeto da equipe).")
        if tracked(self.project, self.name):
            raise AcoplarError(f"{self.name}/ já está versionado no repositório da equipe; escolha outro nome.")
        if tracked(self.project, "CLAUDE.local.md"):
            raise AcoplarError("CLAUDE.local.md é versionado pela equipe; não dá para usá-lo como arquivo pessoal.")
        clashes = [s for s in SKILLS if tracked(self.project, f".claude/skills/{s}")]
        if clashes:
            raise AcoplarError(f"A equipe já versiona skills com o mesmo nome: {', '.join(clashes)}.")

    # ---------- passos ----------
    def overlay_marker(self) -> None:
        marker = self.root / "overlay"
        if not marker.exists():
            marker.write_text(OVERLAY_MARKER_TEXT.format(name=self.name), encoding="utf-8")
            self.notes.append(f"criado {self.name}/overlay — faça commit dele no seu repositório Phoenix")

    def exclude(self, install: bool) -> None:
        path = git_path(self.project, "info/exclude")
        path.parent.mkdir(parents=True, exist_ok=True)
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        entries = [f"/{self.name}/", "/CLAUDE.local.md", "/.claude/settings.local.json",
                   *(f"/.claude/skills/{s}/" for s in SKILLS)]
        path.write_text(replace_block(text, BEGIN, END, "\n".join(entries) if install else None), encoding="utf-8")

    def claude_local(self, install: bool) -> None:
        path = self.project / "CLAUDE.local.md"
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        body = None
        if install:
            imports = [f"@{self.name}/CLAUDE.overlay.md"]
            has_claude_md = (self.project / "CLAUDE.md").exists() or (self.project / ".claude/CLAUDE.md").exists()
            if (self.project / "AGENTS.md").exists() and not has_claude_md:
                # Um CLAUDE.local.md faz o Claude Code deixar de ler o AGENTS.md sozinho; importamos explicitamente.
                imports.insert(0, "@AGENTS.md")
                self.notes.append("o projeto usa AGENTS.md: ele foi importado no CLAUDE.local.md para continuar valendo")
            body = "\n".join(imports)
        new = replace_block(text, MD_BEGIN, MD_END, body)
        if new.strip():
            path.write_text(new, encoding="utf-8")
        elif path.exists():
            path.unlink()

    def settings(self, install: bool) -> None:
        path = self.project / ".claude" / "settings.local.json"
        data: dict = {}
        if path.exists():
            try:
                data = json.loads(path.read_text(encoding="utf-8") or "{}")
            except json.JSONDecodeError as exc:
                raise AcoplarError(f"{path} não é JSON válido ({exc}); corrija antes de acoplar.") from exc
        hooks = data.get("hooks", {})
        for event in ("PreToolUse", "PostToolUse", "PostToolUseFailure", "Stop"):
            entries = [e for e in hooks.get(event, []) if not is_our_hook(e, self.name)]
            if entries:
                hooks[event] = entries
            else:
                hooks.pop(event, None)
        if install:
            hooks.setdefault("PreToolUse", []).append({
                "matcher": "Write|Edit|MultiEdit|NotebookEdit|Bash",
                "hooks": [{"type": "command", "command": hook_command(self.name, "guard_protected.py")}],
            })
            track = {"type": "command", "command": hook_command(self.name, "track_changes.py")}
            hooks.setdefault("PreToolUse", []).append({"matcher": "Bash", "hooks": [track]})
            hooks.setdefault("PostToolUse", []).append({"matcher": "Write|Edit|MultiEdit|NotebookEdit|Bash",
                                                        "hooks": [track]})
            hooks.setdefault("PostToolUseFailure", []).append({"matcher": "Bash", "hooks": [track]})
            hooks.setdefault("Stop", []).append({
                "hooks": [{"type": "command", "command": hook_command(self.name, "stop_gates.py"), "timeout": 600}],
            })
        if hooks:
            data["hooks"] = hooks
        else:
            data.pop("hooks", None)
        if data:
            path.parent.mkdir(exist_ok=True)
            path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        elif path.exists():
            path.unlink()

    def skills(self, install: bool) -> None:
        for skill in SKILLS:
            dest = self.project / ".claude" / "skills" / skill
            ours = (dest / SKILL_MARK).exists()
            if dest.exists() and not ours:
                if install:
                    self.notes.append(f"skill /{skill} não instalada: já existe .claude/skills/{skill} no projeto")
                continue
            if ours:
                shutil.rmtree(dest)
            if install:
                shutil.copytree(self.root / ".claude" / "skills" / skill, dest)
                (dest / SKILL_MARK).write_text(f"Cópia de {self.name}/.claude/skills/{skill}. Não edite aqui.\n",
                                               encoding="utf-8")
        skills_dir = self.project / ".claude" / "skills"
        if not install and skills_dir.exists() and not any(skills_dir.iterdir()):
            skills_dir.rmdir()

    def pre_commit(self, install: bool) -> None:
        if git(self.project, "config", "--get", "core.hooksPath", check=False):
            if install:
                self.notes.append("pre-commit local não instalado: o projeto usa core.hooksPath (hooks da equipe). "
                                  "Os gates rodam pelo hook Stop do Claude Code e com "
                                  f"`bash {self.name}/scripts/gates.sh`.")
            return
        path = git_path(self.project, "hooks") / "pre-commit"
        ours = path.exists() and HOOK_MARK in path.read_text(encoding="utf-8", errors="replace")
        if path.exists() and not ours:
            if install:
                self.notes.append("pre-commit local não instalado: o projeto já tem um. Para incluir os gates, "
                                  f"acrescente nele: bash \"$(git rev-parse --show-toplevel)/{self.name}/scripts/gates.sh\" --fast")
            return
        if not install:
            if ours:
                path.unlink()
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "#!/usr/bin/env bash\n"
            f"{HOOK_MARK}\n"
            "# Roda os gates Phoenix (pessoais) antes dos seus commits neste projeto. Não afeta a equipe.\n"
            "# Pular numa emergência: git commit --no-verify\n"
            f'exec bash "$(git rev-parse --show-toplevel)/{self.name}/scripts/gates.sh" --fast\n',
            encoding="utf-8",
        )
        path.chmod(0o755)

    def phoenix_git_hooks(self) -> None:
        git(self.root, "config", "core.hooksPath", ".githooks")

    # ---------- orquestração ----------
    def install(self) -> list[str]:
        self.check()
        self.overlay_marker()
        self.exclude(True)
        self.claude_local(True)
        self.settings(True)
        self.skills(True)
        self.pre_commit(True)
        self.phoenix_git_hooks()
        return self.notes

    def remove(self) -> list[str]:
        self.pre_commit(False)
        self.skills(False)
        self.settings(False)
        self.claude_local(False)
        self.exclude(False)
        claude_dir = self.project / ".claude"
        if claude_dir.is_dir() and not any(claude_dir.iterdir()):
            claude_dir.rmdir()
        self.notes.append(f"{self.name}/ foi mantido (é o seu repositório privado). Apague-o se quiser.")
        return self.notes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Acopla este repositório Phoenix como overlay de um projeto.")
    parser.add_argument("--remover", action="store_true", help="desfaz a instalação")
    args = parser.parse_args(argv)

    acoplador = Acoplador(Path(__file__).resolve().parent.parent)
    try:
        notes = acoplador.remove() if args.remover else acoplador.install()
    except AcoplarError as exc:
        print(f"ERRO: {exc}")
        return 1
    print(f"overlay {'removido de' if args.remover else 'acoplado a'} {acoplador.project}")
    for note in notes:
        print(f"  - {note}")
    if not args.remover:
        print("Próximos passos: abra o Claude Code na pasta do projeto e rode /iniciar "
              "(configura os gates para a stack do projeto); depois /extrair-spec <modulo>.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
