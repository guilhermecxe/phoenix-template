#!/usr/bin/env python3
"""Cruza os IDs da spec com as referências nos evals. Só biblioteca padrão; vale para qualquer linguagem.

Regras verificadas:
  1. Todo ID ativo da spec é coberto por pelo menos um eval.
  2. Todo ID citado em um eval existe na spec (sem referências órfãs).
  3. IDs não se repetem dentro de uma spec, nem reutilizam um ID removido.
  4. Toda ADR citada na spec ([[0007]]) existe em decisions/.

Convenções:
  spec/<modulo>.md                 itens no formato "- B1: ..." (letras maiúsculas + número)
  item removido                    "- ~~B3~~ motivo" (o ID fica reservado para sempre)
  item sem eval automatizável      "<!-- sem-eval: motivo -->" na mesma linha (vira aviso)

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
NO_EVAL_RE = re.compile(r"<!--\s*sem-eval:\s*(.+?)\s*-->")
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
    no_eval: dict[str, str] = field(default_factory=dict)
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
        no_eval = NO_EVAL_RE.search(line)
        if no_eval:
            spec.no_eval[item] = no_eval.group(1)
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
        if not path.is_file() or SKIP_DIRS & set(path.parts) or path.name.startswith(".") or path.name == "README.md":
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
    total = 0
    for spec in specs.values():
        for item, line in spec.items.items():
            total += 1
            if (spec.module, item) in covered:
                continue
            if item in spec.no_eval:
                warnings.append(f"{spec.path}:{line}: {item} sem eval (justificado: {spec.no_eval[item]})")
            else:
                errors.append(f"{spec.path}:{line}: {item} não é coberto por nenhum eval")
        for adr, line in spec.adr_refs:
            if not list(decisions.glob(f"{adr}-*.md")):
                errors.append(f"{spec.path}:{line}: ADR [[{adr}]] não encontrada em decisions/")

    return errors, warnings, {"specs": len(specs), "itens": total, "cobertos": len(covered)}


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
        f"spec-coverage: {stats['specs']} spec(s), {stats['cobertos']}/{stats['itens']} itens cobertos, "
        f"{len(errors)} erro(s), {len(warnings)} aviso(s)"
    )
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
