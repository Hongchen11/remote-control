#!/usr/bin/env python3
"""Fail when docs/TESTING.md test counts drift from pytest and Android @Test counts."""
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


def documented_jvm_counts(text):
    counts = {}
    for name, count in re.findall(r"(\w+Test\.kt)`?\s*\((\d+) tests", text):
        counts[name] = int(count)
    total = re.search(r"Total\s+(\d+)\s+JVM tests", text)
    return counts, int(total.group(1)) if total else None


def collected_jvm_counts():
    counts = {}
    for path in sorted((ROOT / "android/app/src/test/java/com/example/remotecontrol").glob("*Test.kt")):
        text = path.read_text(encoding="utf-8")
        counts[path.name] = sum(1 for line in text.splitlines() if line.strip().startswith("@Test"))
    return counts


def main():
    testing_text = TESTING.read_text(encoding="utf-8")
    documented, documented_total = documented_counts(testing_text)
    collected = collected_counts()
    problems = []
    jvm_documented, jvm_total = documented_jvm_counts(testing_text)
    jvm_collected = collected_jvm_counts()
    for name in sorted(set(jvm_documented) | set(jvm_collected)):
        if jvm_documented.get(name) != jvm_collected.get(name):
            problems.append(
                f"{name}: TESTING.md says {jvm_documented.get(name, 'no count')} JVM tests, "
                f"@Test count is {jvm_collected.get(name, 0)}"
            )
    jvm_sum = sum(jvm_collected.values())
    if jvm_total != jvm_sum:
        problems.append(f"JVM total: TESTING.md says {jvm_total}, @Test count is {jvm_sum}")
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
    print(
        f"docs/TESTING.md test counts match: {collected_total} pytest tests, "
        f"{jvm_sum} Android JVM tests."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
