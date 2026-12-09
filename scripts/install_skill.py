#!/usr/bin/env python3
"""Interactively install Norma for a supported Agent Skills product."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path
from typing import Callable, TextIO


PRODUCTS = (
    ("GitHub Copilot in VS Code", ".copilot/skills/norma", ".github/skills/norma"),
    ("Codex", ".agents/skills/norma", ".agents/skills/norma"),
    ("Gemini CLI", ".gemini/skills/norma", ".gemini/skills/norma"),
    ("Claude Code", ".claude/skills/norma", ".claude/skills/norma"),
    ("Cursor", ".cursor/skills/norma", ".cursor/skills/norma"),
    ("Hermes Agent", ".hermes/skills/norma", ".hermes/skills/norma"),
)
SKILL_CONTENTS = ("SKILL.md", "README.md", "LICENSE", "requirements.txt", "scripts", "references", "assets")
IGNORED_NAMES = shutil.ignore_patterns(".git", ".venv", "__pycache__", "*.pyc")


def choose(prompt: str, options: tuple[str, ...], input_fn: Callable[[str], str]) -> int:
    while True:
        answer = input_fn(prompt).strip()
        if answer.isdigit() and 1 <= int(answer) <= len(options):
            return int(answer) - 1
        print(f"Enter a number from 1 to {len(options)}.")


def install(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.mkdir()
    for name in SKILL_CONTENTS:
        source_item = source / name
        destination_item = destination / name
        if source_item.is_dir():
            shutil.copytree(source_item, destination_item, ignore=IGNORED_NAMES)
        else:
            shutil.copy2(source_item, destination_item)


def main(
    input_fn: Callable[[str], str] = input,
    output: TextIO = sys.stdout,
    error: TextIO = sys.stderr,
) -> int:
    print("Install Norma for:", file=output)
    print("  1. User-wide", file=output)
    print("  2. This workspace", file=output)
    scope = choose("Choose install scope [1-2]: ", ("User-wide", "This workspace"), input_fn)

    print("Choose a product:", file=output)
    for index, (name, _, _) in enumerate(PRODUCTS, start=1):
        print(f"  {index}. {name}", file=output)
    product = choose(
        f"Choose product [1-{len(PRODUCTS)}]: ",
        tuple(name for name, _, _ in PRODUCTS),
        input_fn,
    )

    name, user_path, workspace_path = PRODUCTS[product]
    root = Path.home() if scope == 0 else Path.cwd()
    destination = root / (user_path if scope == 0 else workspace_path)
    if destination.exists():
        print(f"Installation already exists; refusing to overwrite: {destination}", file=error)
        return 1

    source = Path(__file__).resolve().parents[1]
    install(source, destination)
    print(f"Installed Norma for {name} at {destination}", file=output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
