#!/usr/bin/env python3
"""Checks the API's branch coverage per file against the floor and the ratchet.

    python scripts/check-coverage.py serve_api/coverage.json serve_api/coverage-ratchet.json

coverage.json is coverage.py's JSON report of the API tests, run with --cov-branch.
Every measured file must reach the floor (90%). A file in the ratchet, which maps a
file to the coverage it had when it was listed, must not fall below that number
instead; once it reaches the floor it must leave the list, so the list only shrinks.
Percentages are compared at one decimal, rounded down.

Standard library only. Exit 0 when everything passes, 1 with the problems on stderr,
2 on a usage error.
"""
import json
import math
import sys
from pathlib import Path

FLOOR = 90.0


def one_decimal(percent):
    return math.floor(percent * 10) / 10


def check(report, ratchet, floor=FLOOR):
    """The problems with report against the floor and the ratchet; empty when it passes."""
    problems = []
    measured = {name: one_decimal(data["summary"]["percent_covered"]) for name, data in report["files"].items()}
    for name, percent in sorted(measured.items()):
        if name in ratchet:
            if percent >= floor:
                problems.append(f"{name}: {percent:.1f}% reaches {floor:.0f}%; remove it from the ratchet")
            elif percent < ratchet[name]:
                problems.append(f"{name}: {percent:.1f}% is below its ratchet {ratchet[name]:.1f}%")
        elif percent < floor:
            problems.append(f"{name}: {percent:.1f}% is below {floor:.0f}%")
    for name in sorted(set(ratchet) - set(measured)):
        problems.append(f"{name}: listed in the ratchet but not measured")
    return problems


def main(argv):
    if len(argv) != 2:
        print("usage: check-coverage.py <coverage.json> <coverage-ratchet.json>", file=sys.stderr)
        return 2
    report = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    ratchet = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    problems = check(report, ratchet)
    for problem in problems:
        print(problem, file=sys.stderr)
    if problems:
        return 1
    print(f"Branch coverage: every file reaches {FLOOR:.0f}% or its ratchet ({len(ratchet)} listed).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
