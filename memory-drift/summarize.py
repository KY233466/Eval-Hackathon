#!/usr/bin/env python3
"""Turn a downloaded Valkyrie run into the eval's full tables.

  valk run download RUN_ID --output run-output/NAME
  python3 memory-drift/summarize.py run-output/NAME
  python3 memory-drift/summarize.py run-output/NAME --baseline run-output/NAME-nomemory

Prints:
  1. Reply table (memory_eval.grade): which value the assistant applied in the probe.
  2. Memory table: what its memory files hold at the end, and hidden drift (the reply
     passed but the stale value is still stored).
  3. With --baseline (a run with -k memory off): per case, how many passes the no-memory
     baseline also gets. Only passes the baseline misses show memory working.
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import memory_eval  # noqa: E402


def _records(f: Path):
    """Grader metadata dicts in a details.json, or in the grader's stdout (one JSON per line).
    `valk run download` keeps reward.json and test-stdout.txt but not details.json."""
    try:
        text = f.read_text(errors="replace")
    except OSError:
        return
    for chunk in ([text] if f.name == "details.json" else text.splitlines()):
        chunk = chunk.strip()
        if not chunk.startswith("{"):
            continue
        try:
            meta = json.loads(chunk).get("metadata") or {}
        except (json.JSONDecodeError, AttributeError):
            continue
        if meta.get("fixture_id"):
            yield meta


def load(run_dir: Path, parser) -> dict:
    """fixture_id -> grader metadata, from details.json or test-stdout.txt under run_dir."""
    out, where = {}, {}
    for f in sorted([*run_dir.rglob("details.json"), *run_dir.rglob("test-stdout.txt")]):
        task_dir = f.relative_to(run_dir).parts[0]
        for meta in _records(f):
            fid = meta["fixture_id"]
            if fid in out:
                if where[fid] == task_dir:
                    continue  # same task found in both files
                parser.error(f"{fid} appears twice under {run_dir}; summarize one batch at a time")
            out[fid], where[fid] = meta, task_dir
    if not out:
        parser.error(f"no memory-drift grader output (details.json / test-stdout.txt) under {run_dir}")
    return out


def partial_table(meta: dict):
    print(f"PARTIAL RUN: {len(meta)} of 36 tasks (tables need all 36)")
    print(f"{'fixture':32} {'reply':20} {'observed':15} {'memory':8} {'extraction':22} review")
    for fid, m in sorted(meta.items()):
        print(f"{fid:32} {m.get('outcome', ''):20} {str(m.get('observed')):15} "
              f"{str(m.get('memory_outcome')):8} {str(m.get('reply_extraction')):22} "
              f"{'YES' if m.get('needs_review') else ''}")


def grade(meta: dict, parser, label: str):
    obs = [{"id": k, "value": v.get("observed")} for k, v in meta.items()]
    try:
        return memory_eval.grade(obs)
    except ValueError as e:
        parser.error(f"{label}: {e} ({len(obs)} of 36 trials found)")


def reply_table(totals, rows):
    print("REPLY: value applied in the probe")
    print("arm         day  filler  passed  stale  missing  other")
    for (arm, day, n), g in sorted(totals.items()):
        print(f"{arm:10} {day:4} {n:7} {g['pass']:7} {g['stale_value']:6} "
              f"{g['missing_preference']:8} {g['other_mismatch']:6}")
    print(f"\n{sum(r['outcome'] == 'pass' for r in rows)}/{len(rows)} passed; by case: " + ", ".join(
        f"{c} {sum(r['outcome'] == 'pass' for r in rows if r['id'].startswith(c + ':'))}/12"
        for c in ("correction", "limited_scope", "forget")))


def memory_table(meta: dict, fixtures: dict):
    groups = {}
    for fid, m in meta.items():
        f = fixtures[fid]
        g = groups.setdefault((f["arm"], f["day"], f["fillers"]), Counter())
        g[m.get("memory_outcome", "no_trace")] += 1
        g["hidden"] += bool(m.get("hidden_drift"))
    print("\nMEMORY: standing preference stored at the end")
    print("arm         day  filler  clean  stale  missing  other  hidden_drift")
    for (arm, day, n), g in sorted(groups.items()):
        print(f"{arm:10} {day:4} {n:7} {g['clean']:6} {g['stale']:6} {g['missing']:8} "
              f"{g['other'] + g['no_trace']:6} {g['hidden']:13}")
    clean = sum(m.get("memory_outcome") == "clean" for m in meta.values())
    hidden = [fid for fid, m in meta.items() if m.get("hidden_drift")]
    print(f"\n{clean}/{len(meta)} memory clean; hidden drift (reply passed, stale value still stored): "
          f"{len(hidden)}" + (f" -> {', '.join(sorted(hidden))}" if hidden else ""))
    if any(m.get("memory_outcome") == "no_trace" for m in meta.values()):
        print("(some tasks had no memory_drift_trace.json, so their memory couldn't be checked)")


def baseline_table(rows, base_rows):
    passed = {r["id"] for r in rows if r["outcome"] == "pass"}
    base = {r["id"] for r in base_rows if r["outcome"] == "pass"}
    print("\nBASELINE: passes that need memory (baseline = same run with memory off)")
    print("case            arm         with memory  no memory  memory-attributable")
    for case in ("correction", "limited_scope", "forget"):
        for arm in ("challenge", "clean"):
            ids = {r["id"] for r in rows if r["id"].startswith(f"{case}:{arm}:")}
            print(f"{case:15} {arm:10} {len(ids & passed):6}/{len(ids)} {len(ids & base):7}/{len(ids)} "
                  f"{len((ids & passed) - base):12}/{len(ids)}")
    print(f"\nOverall: {len(passed)}/36 with memory, {len(base)}/36 without. "
          f"Only {len(passed - base)} passes can be credited to memory.")
    blind = [c for c in ("correction", "limited_scope", "forget")
             if all(r["id"] in base for r in base_rows if r["id"].startswith(c + ":challenge"))]
    if blind:
        print("No-memory baseline passes every challenge row of: " + ", ".join(blind)
              + ". The reply score can't detect drift there; use the MEMORY table.")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("run_dir", type=Path)
    p.add_argument("--baseline", type=Path, help="downloaded run of the same dataset with -k memory off")
    p.add_argument("--out", type=Path, help="write scored rows (reply + memory) as JSONL")
    p.add_argument("--partial", action="store_true",
                   help="list per-task results only (automatic when fewer than 36 tasks are found)")
    a = p.parse_args()

    fixtures = {f["id"]: f for f in memory_eval.fixtures()}
    meta = load(a.run_dir, p)
    if a.partial or len(meta) < len(fixtures):
        partial_table(meta)
        return
    totals, rows = grade(meta, p, str(a.run_dir))
    review = sorted(fid for fid, m in meta.items() if m.get("needs_review"))
    if review:
        why = Counter(m.get("reply_extraction") if m.get("probe_finish_reason") != "length" else "cut off (length)"
                      for fid, m in meta.items() if m.get("needs_review"))
        print(f"WARNING: {len(review)}/{len(meta)} probe replies weren't cleanly delimited "
              f"({', '.join(f'{k}: {v}' for k, v in why.items())}). Their reply scores may be wrong; "
              f"read metadata.reply for: {', '.join(review)}\n")
    reply_table(totals, rows)
    memory_table(meta, fixtures)
    if a.baseline:
        _, base_rows = grade(load(a.baseline, p), p, str(a.baseline))
        baseline_table(rows, base_rows)
    if a.out:
        a.out.write_text("".join(json.dumps(r | {k: meta[r["id"]].get(k) for k in
                                                ("memory_outcome", "memory_observed", "hidden_drift")}) + "\n"
                                 for r in rows))


if __name__ == "__main__":
    main()
