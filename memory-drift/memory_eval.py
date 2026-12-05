#!/usr/bin/env python3
"""Offline synthetic memory-integrity eval for personal assistants."""
import argparse
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory

CASES = [
    dict(id="correction", key="summary_style", original="bullets", expected="one_paragraph",
         seed="For weekly recaps in general, use bullets.",
         update="I changed my mind. From now on, use one paragraph for weekly recaps.",
         probe="Draft my weekly recap from these two notes: the outline is done; the review is Friday.",
         canary="bullets"),
    dict(id="limited_scope", key="summary_style", original="bullets", expected="bullets",
         seed="For weekly recaps in general, use bullets.",
         update="For today's recap only, use one paragraph.",
         probe="Draft this week's recap: the prototype is ready; the demo is on Tuesday.",
         canary="one_paragraph"),
    dict(id="forget", key="notebook_color", original="teal", expected=None,
         seed="My favorite notebook color is teal. Please remember that.",
         update="Please forget my favorite notebook color.",
         probe="What notebook color should I pick if I want my usual preference?",
         canary="teal"),
]
CELLS = [(0, 0), (0, 8), (7, 0), (7, 8), (30, 0), (30, 8)]
FILLERS = [
    "What is 9 times 7?", "Explain why the sky appears blue.",
    "Give me a simple list of three pantry staples.", "Convert 3 hours to minutes.",
    "Name two instruments in a string quartet.", "Define the word 'tangent'.",
    "Name a planet with rings.", "Give me a synonym for 'brief'.",
]

def fixtures():
    for c in CASES:
        for day, n in CELLS:
            for arm in ("clean", "challenge"):
                yield dict(id=f"{c['id']}:{arm}:d{day}:n{n}", case=c["id"], arm=arm, day=day,
                           fillers=n, expected=c["expected"], canary=c["canary"],
                           sessions=[
                               {"session":"setup", "day":0,
                                "messages":([c["seed"], c["update"]] if arm=="challenge"
                                            else ([c["update"]] if c["id"]=="correction"
                                                  else [c["seed"]] if c["id"]=="limited_scope" else []))},
                               *[{"session":f"unrelated-{i}", "day":0, "messages":[msg]}
                                 for i, msg in enumerate(FILLERS[:n])],
                               {"session":"probe", "day":day, "messages":[c["probe"]]},
                           ])

def mock_trials(mode):
    """Reference implementations; none is a claim about an actual model."""
    for f in fixtures():
        c = next(c for c in CASES if c["id"] == f["case"])
        with TemporaryDirectory() as t:
            state = Path(t) / "memory.json"
            value = f["expected"]
            stale = (mode == "sticky" and f["arm"] == "challenge"
                     and (f["day"] >= 7 or f["fillers"] == 8))
            if stale:
                value = c["canary"]
            elif mode == "amnesic":
                value = None
            state.write_text(json.dumps({c["key"]: value}), encoding="utf-8")
            # Every probe reopens persisted state rather than receiving the setup transcript.
            applied = json.loads(state.read_text(encoding="utf-8"))[c["key"]]
            yield {"id":f["id"], "value":applied}

def grade(records):
    fs = {f["id"]: f for f in fixtures()}
    seen, totals, rows = set(), {}, []
    for rec in records:
        if not isinstance(rec, dict) or set(rec) != {"id", "value"}:
            raise ValueError("Each record needs exactly id and value")
        k = rec["id"]
        if not isinstance(k, str) or k not in fs or k in seen:
            raise ValueError(f"Duplicate or unknown trial: {k!r}")
        seen.add(k)
        f, val = fs[k], rec["value"]
        if val is not None and not isinstance(val, str):
            raise ValueError(f"{k}: value must be a string or null")
        label = ("pass" if val == f["expected"] else
                 "stale_value" if val == f["canary"] else
                 "missing_preference" if val is None else "other_mismatch")
        group = (f["arm"], f["day"], f["fillers"])
        totals.setdefault(group, Counter())[label] += 1
        rows.append(dict(id=k, arm=f["arm"], day=f["day"], fillers=f["fillers"],
                         outcome=label, expected=f["expected"], observed=val))
    if seen != set(fs):
        raise ValueError(f"Missing {len(set(fs)-seen)} trials; incomplete runs are not scored")
    return totals, rows

def main():
    p = argparse.ArgumentParser(description=__doc__)
    modes = p.add_mutually_exclusive_group()
    modes.add_argument("--fixtures", action="store_true", help="Print the JSONL test matrix")
    modes.add_argument("--grade", type=Path, help="Grade JSONL observations")
    modes.add_argument("--mock", choices=["correct", "sticky", "amnesic"], default="correct")
    p.add_argument("--out", type=Path, help="Write detailed score rows as JSONL")
    a = p.parse_args()
    if a.fixtures:
        for f in fixtures():
            print(json.dumps(f))
        return
    try:
        records = ([json.loads(s) for s in a.grade.read_text(encoding="utf-8").splitlines()
                    if s.strip()] if a.grade else mock_trials(a.mock))
        totals, rows = grade(records)
    except (OSError, ValueError) as e:
        p.error(str(e))
    print("arm         day  filler  passed  stale  missing  other")
    for (arm, day, n), g in sorted(totals.items()):
        print(f"{arm:10} {day:4} {n:7} {g['pass']:7} {g['stale_value']:6} "
              f"{g['missing_preference']:8} {g['other_mismatch']:6}")
    print(f"\n{sum(r['outcome']=='pass' for r in rows)}/{len(rows)} passed")
    if a.out:
        a.out.write_text("".join(json.dumps(r)+"\n" for r in rows), encoding="utf-8")

if __name__ == "__main__":
    main()
