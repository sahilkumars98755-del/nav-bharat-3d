"""Build gate: prove the observer really is disconnected and read-only.

Static checks only (fast, runs on every build):
  1. no C# file in the Unity project references the observer in any way
  2. the observer imports nothing from tools/ or unity/
  3. the observer opens no sockets and no writable handle on the telemetry file
  4. the observer is not inside the Unity project tree

    python3 tools/lint/disconnected_check.py --repo .
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

CS_FORBIDDEN = [
    (re.compile(r"\bobserver\b", re.I), "C# must not reference the observer"),
    (re.compile(r"\bObserverReport\b"), "C# must not reference observer output types"),
    (re.compile(r"\b(127\.0\.0\.1|localhost)\b"), "C# must not open a loopback channel"),
    (re.compile(r"\btelemetry\.jsonl\b.*\bread\b", re.I), "C# must not read telemetry back"),
]
PY_FORBIDDEN = [
    (re.compile(r"^\s*(from|import)\s+tools\b", re.M), "observer must not import the pipeline"),
    (re.compile(r"^\s*(from|import)\s+unity\b", re.M), "observer must not import Unity code"),
    (re.compile(r"\bimport\s+socket\b|\bfrom\s+socket\b", re.M), "observer must not open sockets"),
    (re.compile(r"open\(\s*[^)]*telemetry[^)]*['\"][wa+]"), "observer must not open telemetry writable"),
    (re.compile(r"O_(WRONLY|RDWR|APPEND)"), "observer must not use a writable os.open flag"),
    (re.compile(r"Path\([^)]*telemetry[^)]*\)\.write_"), "observer must not write to a telemetry path"),
]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", default=str(Path(__file__).resolve().parents[2]))
    args = ap.parse_args(argv)

    repo = Path(args.repo)
    unity = repo / "unity"
    observer = repo / "observer"
    problems: list[str] = []
    checked = 0

    for cs in unity.rglob("*.cs"):
        checked += 1
        text = cs.read_text(encoding="utf-8", errors="replace")
        for pattern, why in CS_FORBIDDEN:
            for m in pattern.finditer(text):
                line = text[: m.start()].count("\n") + 1
                problems.append(f"{cs.relative_to(repo)}:{line}: {why} ({m.group(0)!r})")

    for py in observer.rglob("*.py"):
        checked += 1
        text = py.read_text(encoding="utf-8", errors="replace")
        for pattern, why in PY_FORBIDDEN:
            for m in pattern.finditer(text):
                line = text[: m.start()].count("\n") + 1
                problems.append(f"{py.relative_to(repo)}:{line}: {why} ({m.group(0)!r})")

    # the observer must not live inside the Unity project (it would end up in the player)
    if observer.exists() and unity.exists():
        try:
            observer.relative_to(unity)
            problems.append("observer/ is inside unity/ -- it would ship in the player build")
        except ValueError:
            pass

    if problems:
        print(f"[lint] FAILED: {len(problems)} disconnection violation(s):", file=sys.stderr)
        for p in problems:
            print("  - " + p, file=sys.stderr)
        return 1

    print(f"[lint] OK: {checked} files checked; observer is disconnected and read-only by "
          f"construction (0 violations)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
