#!/usr/bin/env python3
"""Regenerate the concept catalog in README.md from each concept's README.

    python3 tools/catalog.py          # rewrite the table
    python3 tools/catalog.py --check  # exit 1 if the table is stale (CI)

A category is any top-level directory with an __init__.py. A concept is any
directory inside it with a README.md. Title, summary and status come from that
README: its first "# " heading, its first "> " line and its
"<!-- status: ... -->" comment.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
START, END = "<!-- catalog:start -->", "<!-- catalog:end -->"
PREFERRED_ORDER = [
    "workflows",
    "apis",
    "principles",
    "paradigms",
    "patterns",
    "architecture",
    "concurrency",
]


def categories() -> list[Path]:
    found = [p for p in ROOT.iterdir() if p.is_dir() and (p / "__init__.py").exists()]
    rank = {name: i for i, name in enumerate(PREFERRED_ORDER)}
    return sorted(found, key=lambda p: (rank.get(p.name, len(rank)), p.name))


def first(pattern: str, text: str, default: str) -> str:
    match = re.search(pattern, text, re.MULTILINE)
    return match.group(1).strip() if match else default


def rows() -> list[str]:
    out = []
    for category in categories():
        for readme in sorted(category.glob("*/README.md")):
            text = readme.read_text()
            title = first(r"^# (.+)$", text, readme.parent.name)
            summary = first(r"^> (.+)$", text, "")
            status = first(r"<!-- status: (\w+) -->", text, "draft")
            link = readme.parent.relative_to(ROOT).as_posix()
            out.append(f"| {category.name} | [{title}]({link}/) | {summary} | {status} |")
    return out


def table() -> str:
    header = ["| Category | Concept | What it buys you | Status |", "|---|---|---|---|"]
    body = rows() or ["| | _nothing yet_ | | |"]
    return "\n".join(header + body)


def render(readme: str) -> str:
    head, _, rest = readme.partition(START)
    _, _, tail = rest.partition(END)
    return f"{head}{START}\n{table()}\n{END}{tail}"


def main(argv: list[str]) -> int:
    current = README.read_text()
    if START not in current or END not in current:
        print(f"README.md needs the markers {START} and {END}", file=sys.stderr)
        return 1
    updated = render(current)
    if "--check" in argv:
        if updated != current:
            print("README.md catalog is stale. Run: make catalog", file=sys.stderr)
            return 1
        print("catalog is up to date")
        return 0
    if updated == current:
        print("catalog already up to date")
    else:
        README.write_text(updated)
        print("catalog updated")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
