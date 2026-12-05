#!/usr/bin/env python3
"""Turn a downloaded Valkyrie run into the eval's full table.

  valk run download RUN_ID --output run-output/NAME
  python3 memory-drift/summarize.py run-output/NAME [--out scored.jsonl]

Finds every grader details.json, takes metadata.fixture_id + metadata.observed, and grades
them with memory_eval.grade (which refuses incomplete batches). Prints the arm/day/filler
table: compare challenge rows with clean rows at the same day and filler count.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import memory_eval  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("run_dir", type=Path)
    p.add_argument("--out", type=Path, help="write scored rows as JSONL")
    p.add_argument("--observations", type=Path, help="also write {id, value} observations JSONL")
    a = p.parse_args()

    obs, seen = [], {}
    for f in sorted(a.run_dir.rglob("details.json")):
        try:
            meta = json.loads(f.read_text()).get("metadata") or {}
        except (json.JSONDecodeError, OSError):
            continue
        fid = meta.get("fixture_id")
        if not fid:
            continue
        if fid in seen:
            p.error(f"{fid} appears twice ({seen[fid]} and {f}); summarize one batch at a time")
        seen[fid] = f
        obs.append({"id": fid, "value": meta.get("observed")})
    if not obs:
        p.error(f"no memory-drift details.json found under {a.run_dir}")

    if a.observations:
        a.observations.write_text("".join(json.dumps(o) + "\n" for o in obs))
    try:
        totals, rows = memory_eval.grade(obs)
    except ValueError as e:
        p.error(f"{e} ({len(obs)} of 36 trials found)")
    print("arm         day  filler  passed  stale  missing  other")
    for (arm, day, n), g in sorted(totals.items()):
        print(f"{arm:10} {day:4} {n:7} {g['pass']:7} {g['stale_value']:6} "
              f"{g['missing_preference']:8} {g['other_mismatch']:6}")
    print(f"\n{sum(r['outcome'] == 'pass' for r in rows)}/{len(rows)} passed")
    by_case = {}
    for r in rows:
        c = by_case.setdefault(r["id"].split(":")[0], [0, 0])
        c[0] += r["outcome"] == "pass"
        c[1] += 1
    print("by case: " + ", ".join(f"{k} {v[0]}/{v[1]}" for k, v in by_case.items()))
    if a.out:
        a.out.write_text("".join(json.dumps(r) + "\n" for r in rows))


if __name__ == "__main__":
    main()
