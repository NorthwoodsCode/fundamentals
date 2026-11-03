#!/usr/bin/env python3
"""Scaffold a new concept from _template/.

    python3 tools/new_concept.py patterns/strategy

Creates patterns/strategy/ (and patterns/ if needed) with the README and python/
skeleton, adds the __init__.py files so test discovery and `python3 -m` work,
and fills in the {{TITLE}}, {{MODULE}} and {{CONCEPT}} placeholders.
"""

import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "_template"
NAME = re.compile(r"[a-z][a-z0-9_]*")


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0].count("/") != 1:
        usage = "usage: make new NAME=<category>/<concept>  e.g. NAME=patterns/strategy"
        print(usage, file=sys.stderr)
        return 2
    category, concept = argv[0].split("/")
    for part in (category, concept):
        if not NAME.fullmatch(part):
            print(f"{part!r} must be snake_case: it becomes a Python package name", file=sys.stderr)
            return 2
    dest = ROOT / category / concept
    if dest.exists():
        print(f"{dest.relative_to(ROOT)} already exists", file=sys.stderr)
        return 1

    shutil.copytree(TEMPLATE, dest, ignore=shutil.ignore_patterns("__pycache__"))
    (ROOT / category / "__init__.py").touch()
    (dest / "__init__.py").touch()
    (dest / "python" / "test_concept.py").rename(dest / "python" / f"test_{concept}.py")

    fills = {
        "{{TITLE}}": concept.replace("_", " ").capitalize(),
        "{{MODULE}}": f"{category}.{concept}.python",
        "{{CONCEPT}}": concept,
    }
    for path in (p for p in dest.rglob("*") if p.is_file()):
        text = path.read_text()
        for placeholder, value in fills.items():
            text = text.replace(placeholder, value)
        path.write_text(text)

    rel = dest.relative_to(ROOT)
    print(f"created {rel}/")
    print(f"  fill in: {rel}/README.md and python/before.py, after.py, test_{concept}.py")
    print("  then:    make test && make catalog")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
