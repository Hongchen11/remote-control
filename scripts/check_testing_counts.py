#!/usr/bin/env python3
"""Fail when docs/TESTING.md test counts drift from pytest collection.

Note: Android JVM `@Test` counts under
`android/app/src/test/java/com/example/remotecontrol/*.kt` are not verified
by this script; keep them in sync in docs/TESTING.md, docs/PROTOCOL.md, and
docs/ROADMAP.md when adding or removing Kotlin unit tests.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTING = ROOT / "docs" / "TESTING.md"


def documented_counts(text):
    counts = {}
    for name, count in re.findall(r"\|\s*`(test_[\w]+\.py)`\s*\|\s*(\d+)\s*\|", text):
        counts[name] = int(count)
    total = re.search(r"Total:\s*(\d+)\s+tests", text)
    return counts, int(total.group(1)) if total else None


def collected_counts():
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "tests"],
        cwd=ROOT / "agent", capture_output=True, text=True, check=False,
    )
    if proc.returncode != 0:
        print(proc.stdout)
        print(proc.stderr, file=sys.stderr)
        raise SystemExit("pytest --collect-only failed")
    counts = {}
    for line in proc.stdout.splitlines():
        match = re.match(r"tests/(test_[\w]+\.py): (\d+)$", line.strip())
        if match:
            counts[match.group(1)] = int(match.group(2))
    return dict(counts)


def main():
    documented, documented_total = documented_counts(TESTING.read_text(encoding="utf-8"))
    collected = collected_counts()
    problems = []
    for name in sorted(set(documented) | set(collected)):
        if documented.get(name) != collected.get(name):
            problems.append(
                f"{name}: TESTING.md says {documented.get(name, 'no row')}, "
                f"pytest collects {collected.get(name, 0)}"
            )
    collected_total = sum(collected.values())
    if documented_total != collected_total:
        problems.append(f"total: TESTING.md says {documented_total}, pytest collects {collected_total}")
    if problems:
        print("docs/TESTING.md test counts are stale:")
        print("\n".join(problems))
        return 1
    print(f"docs/TESTING.md test counts match pytest collection ({collected_total} tests).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
