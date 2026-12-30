#!/usr/bin/env python3
"""Fail when a relative link in a Markdown file points to a missing file.

Checks every .md file in the repository, except hidden folders. Links that
start with http:, https:, mailto: or # are not file links and are skipped.
External links are not checked here; the known external-link exceptions are
listed in EXTERNAL_LINKS_IGNORED.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# External links that are known and do not need a network check.
EXTERNAL_LINKS_IGNORED = {
    "https://github.com/gaurav09x/remote-control",
    "https://github.com/gaurav09x/remote-control/releases",
}
LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
SKIP_PREFIX = ("http://", "https://", "mailto:", "#")


def markdown_files(root: Path) -> list[Path]:
    files = []
    for path in sorted(root.rglob("*.md")):
        if any(part.startswith(".") for part in path.relative_to(root).parts[:-1]):
            continue
        files.append(path)
    return files


def relative_links(text: str) -> list[str]:
    """Return the relative link targets outside fenced code blocks."""
    links = []
    in_fence = False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        for target in LINK.findall(line):
            if target.startswith(SKIP_PREFIX) or target in EXTERNAL_LINKS_IGNORED:
                continue
            links.append(target.split("#", 1)[0])
    return [link for link in links if link]


def check(root: Path = ROOT) -> list[str]:
    problems = []
    for md in markdown_files(root):
        text = md.read_text(encoding="utf-8")
        for link in relative_links(text):
            target = (md.parent / link).resolve()
            if not target.exists():
                problems.append(f"{md.relative_to(root)}: broken link {link}")
    return problems


def main() -> int:
    problems = check()
    if problems:
        print("Documentation link check failed:")
        print("\n".join(problems))
        return 1
    print(f"Documentation links OK in {len(markdown_files(ROOT))} Markdown files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
