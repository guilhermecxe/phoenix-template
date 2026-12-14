#!/usr/bin/env python3
"""Cruza os IDs da spec com as referências nos evals. Só biblioteca padrão; vale para qualquer linguagem.

Regras verificadas:
  1. Todo ID ativo da spec é coberto por pelo menos um eval.
  2. Todo ID citado em um eval existe na spec (sem referências órfãs).
  3. IDs não se repetem dentro de uma spec, nem reutilizam um ID removido.
  4. Toda ADR citada na spec ([[0007]]) existe em decisions/.
  5. Todo item manual tem um roteiro em evals/<modulo>/manual/<ID>.md (com "## Passos" e
     "## Resultado esperado"), e todo roteiro corresponde a um item marcado como manual.

Convenções:
  spec/<modulo>.md                 itens no formato "- B1: ..." (letras maiúsculas + número)
  item removido                    "- ~~B3~~ motivo" (o ID fica reservado para sempre)
  item verificado por uma pessoa   "<!-- manual -->" na mesma linha; o roteiro fica em
                                   evals/<modulo>/manual/<ID>.md (modelo: evals/_roteiro-manual.md)

  evals/<modulo>/**                qualquer arquivo de texto, em qualquer linguagem, declarando o que cobre:
    comentário ou chave            covers: B1, I2        (ou "cobre: [B1, I2]" em YAML/JSON)
    chamada/anotação               covers("B1", "I2")    (ex.: @pytest.mark.covers, helper em JS/Go/Rust)
  referência a outro módulo        outro_modulo:B1

Uso: python3 scripts/check_spec_coverage.py [--root DIR]
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

ID = r"[A-Z]{1,3}\d+"
QID = rf"(?:[a-z0-9_-]+:)?{ID}"

ITEM_RE = re.compile(rf"^\s*[-*]\s+\**({ID})\**\s*:")
REMOVED_RE = re.compile(rf"^\s*[-*]\s+~~\s*({ID})\s*~~")
MANUAL_RE = re.compile(r"<!--\s*manual\s*-->")
LEGACY_NO_EVAL_RE = re.compile(r"<!--\s*sem-eval\b")
GUIDE_SECTIONS = ("## Passos", "## Resultado esperado")
ADR_REF_RE = re.compile(r"\[\[(\d{4})\]\]")
# covers: B1, I2   |   cobre: [B1, I2]   |   "covers": ["B1"]
LIST_RE = re.compile(rf"""\b(?:covers|cobre)["']?\s*[:=]\s*\[?\s*((?:["']?{QID}["']?\s*,?\s*)+)""")
# covers("B1", 'I2')
CALL_RE = re.compile(r"\b(?:covers|cobre)\s*\(([^)]*)\)")
TOKEN_RE = re.compile(rf"(?:([a-z0-9_-]+):)?({ID})")
SKIP_DIRS = {"__pycache__", "node_modules", "target", "build", "dist", ".venv", "vendor"}


@dataclass
class Spec:
    module: str
    path: Path
    items: dict[str, int] = field(default_factory=dict)
    manual: set[str] = field(default_factory=set)
    removed: set[str] = field(default_factory=set)
    adr_refs: list[tuple[str, int]] = field(default_factory=list)


@dataclass
class Ref:
    module: str
    item: str
    where: str


def parse_spec(path: Path, errors: list[str]) -> Spec:
    spec = Spec(module=path.stem, path=path)
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        spec.adr_refs += [(adr, n) for adr in ADR_REF_RE.findall(line)]
        removed = REMOVED_RE.match(line)
        if removed:
            spec.removed.add(removed.group(1))
            continue
        m = ITEM_RE.match(line)
        if not m:
            continue
        item = m.group(1)
        if item in spec.items:
            errors.append(f"{path}:{n}: ID duplicado {item} (já definido na linha {spec.items[item]})")
            continue
        spec.items[item] = n
        if MANUAL_RE.search(line):
            spec.manual.add(item)
        if LEGACY_NO_EVAL_RE.search(line):
            errors.append(f"{path}:{n}: '<!-- sem-eval -->' não é mais aceito; marque {item} com '<!-- manual -->' "
                          f"e escreva o roteiro em evals/{spec.module}/manual/{item}.md")
    for item in sorted(spec.items.keys() & spec.removed):
        errors.append(f"{path}: ID {item} reutilizado — ele foi removido antes; use um ID novo")
    return spec


def refs_in_file(path: Path, module: str) -> list[Ref]:
    try:
        text = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return []  # binário ou ilegível: ignora
    refs: list[Ref] = []
    for n, line in enumerate(text.splitlines(), 1):
        chunks = [m.group(1) for m in LIST_RE.finditer(line)] + [m.group(1) for m in CALL_RE.finditer(line)]
        for chunk in chunks:
            for mod, item in TOKEN_RE.findall(chunk):
                refs.append(Ref(module=mod or module, item=item, where=f"{path}:{n}"))
    return refs


def collect_refs(evals_dir: Path) -> list[Ref]:
    refs: list[Ref] = []
    if not evals_dir.exists():
        return refs
    for path in sorted(evals_dir.rglob("*")):
        if (not path.is_file() or SKIP_DIRS & set(path.parts) or path.name.startswith((".", "_"))
                or path.name == "README.md"):
            continue
        rel = path.relative_to(evals_dir)
        module = rel.parts[0] if len(rel.parts) > 1 else ""
        refs += refs_in_file(path, module)
    return refs


def check(root: Path) -> tuple[list[str], list[str], dict[str, int]]:
    errors: list[str] = []
    warnings: list[str] = []
    specs = {
        p.stem: parse_spec(p, errors)
        for p in sorted((root / "spec").glob("*.md"))
        if not p.name.startswith("_")
    }

    covered: set[tuple[str, str]] = set()
    for ref in collect_refs(root / "evals"):
        if not ref.module:
            errors.append(f"{ref.where}: eval fora de evals/<modulo>/ — use 'modulo:{ref.item}'")
            continue
        spec = specs.get(ref.module)
        if spec is None:
            errors.append(f"{ref.where}: cobre {ref.module}:{ref.item}, mas spec/{ref.module}.md não existe")
        elif ref.item not in spec.items:
            status = "foi removido" if ref.item in spec.removed else "não existe"
            errors.append(f"{ref.where}: cobre {ref.module}:{ref.item}, que {status} na spec")
        else:
            covered.add((ref.module, ref.item))

    decisions = root / "decisions"
    total = manual = 0
    for spec in specs.values():
        for item, line in spec.items.items():
            total += 1
            if item in spec.manual:
                manual += 1
                errors += check_guide(root, spec, item, line)
            elif (spec.module, item) not in covered:
                errors.append(f"{spec.path}:{line}: {item} não é coberto por nenhum eval "
                              f"(se só uma pessoa pode verificá-lo, marque com '<!-- manual -->')")
        for adr, line in spec.adr_refs:
            if not list(decisions.glob(f"{adr}-*.md")):
                errors.append(f"{spec.path}:{line}: ADR [[{adr}]] não encontrada em decisions/")

    errors += orphan_guides(root, specs)
    return errors, warnings, {"specs": len(specs), "itens": total, "cobertos": len(covered), "manuais": manual}


def check_guide(root: Path, spec: Spec, item: str, line: int) -> list[str]:
    """Item manual: o roteiro precisa existir, declarar o ID e ter passos e resultado esperado."""
    rel = f"evals/{spec.module}/manual/{item}.md"
    guide = root / rel
    if not guide.is_file():
        return [f"{spec.path}:{line}: {item} é manual, mas não tem roteiro em {rel} (modelo: evals/_roteiro-manual.md)"]
    text = guide.read_text(encoding="utf-8")
    problems = []
    if not any(ref.item == item and ref.module == spec.module for ref in refs_in_file(guide, spec.module)):
        problems.append(f"{rel}: o roteiro precisa declarar 'covers: {item}'")
    missing = [s for s in GUIDE_SECTIONS if s not in text]
    if missing:
        problems.append(f"{rel}: faltam as seções {', '.join(missing)}")
    return problems


def orphan_guides(root: Path, specs: dict[str, Spec]) -> list[str]:
    """Todo roteiro em evals/<modulo>/manual/ precisa corresponder a um item marcado como manual."""
    errors = []
    for guide in sorted((root / "evals").glob("*/manual/*.md")):
        module, item = guide.parent.parent.name, guide.stem
        spec = specs.get(module)
        if spec is None or item not in spec.items:
            errors.append(f"{guide.relative_to(root)}: roteiro para {module}:{item}, que não existe na spec")
        elif item not in spec.manual:
            errors.append(f"{guide.relative_to(root)}: roteiro manual para {item}, mas o item não está marcado "
                          "com '<!-- manual -->'")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Cruza IDs da spec com os evals.")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    args = parser.parse_args(argv)

    errors, warnings, stats = check(args.root)
    for w in warnings:
        print(f"aviso: {w}")
    for e in errors:
        print(f"ERRO: {e}")
    print(
        f"spec-coverage: {stats['specs']} spec(s), {stats['itens']} itens ({stats['manuais']} manuais), "
        f"{len(errors)} erro(s)"
    )
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
