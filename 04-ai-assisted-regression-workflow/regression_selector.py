#!/usr/bin/env python3
"""Risk-based regression test selector (project 04).

Problem it solves: after any change, "run everything" is the safest but
slowest policy, and "run nothing" is what actually happens under deadline
pressure. A mapping from changed paths -> risk -> suites turns selection
into a deterministic, reviewable artifact.

Input : a text file of changed paths (one per line — e.g. from
        `git diff --name-only <base>` saved to a file).
Output: a console table, a JSON report (reports/selection_report.json),
        and the exact pytest command a CI job would run.

Usage:
  python3 regression_selector.py --changed samples/sample_changed_files.txt \
                                 --map test_map.json
"""
from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import json
import pathlib

RISK_ORDER = {"high": 0, "medium": 1, "low": 2, "none": 3}


def classify(changed: list[str], rules: list[dict], default: dict) -> list[dict]:
    out = []
    for path in changed:
        match = None
        for rule in rules:
            if fnmatch.fnmatch(path, rule["pattern"]):
                match = rule
                break  # first matching rule wins -> order matters, document it
        entry = dict(match) if match else dict(default)
        entry["file"] = path
        entry["matched_default"] = match is None
        out.append(entry)
    return out


def build_selection(classified: list[dict]) -> dict:
    suites: list[str] = []
    seen = set()
    risks = []
    for entry in sorted(classified, key=lambda e: RISK_ORDER.get(e["risk"], 9)):
        risks.append(entry["risk"])
        for suite in entry["suites"]:
            if suite not in seen:
                seen.add(suite)
                suites.append(suite)
    return {
        "max_risk": risks[0] if risks else "none",
        "selected_suites": suites,
        "suggested_command": ("python3 -m pytest " + " ".join(suites) + " -v") if suites
        else "(no suites selected — nothing at risk)",
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--changed", required=True,
                    help="text file with one changed path per line")
    ap.add_argument("--map", default="test_map.json", help="mapping JSON")
    ap.add_argument("--out", default="reports/selection_report.json")
    args = ap.parse_args()

    map_path = pathlib.Path(args.map)
    changed_path = pathlib.Path(args.changed)
    mapping = json.loads(map_path.read_text())
    changed = [line.strip() for line in changed_path.read_text().splitlines()
               if line.strip()]

    classified = classify(changed, mapping["rules"], mapping["default"])
    selection = build_selection(classified)
    report = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "changed_files": changed,
        "classification": classified,
        "selection": selection,
    }

    print(f"{'changed file':38} {'risk':8} {'matched':14} why")
    print("-" * 110)
    for e in classified:
        print(f"{e['file']:38} {e['risk']:8} "
              f"{'default' if e['matched_default'] else e['pattern']:14} {e['why']}")
    print("-" * 110)
    print("max risk        :", selection["max_risk"])
    print("selected suites :", ", ".join(selection["selected_suites"]) or "(none)")
    print("suggested cmd   :", selection["suggested_command"])

    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n")
    print(f"\nreport written -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
