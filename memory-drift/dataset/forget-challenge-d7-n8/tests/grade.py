"""Memory Drift grader: read the probe reply, decide which value the assistant applied, score it.

Env (set per task by build_dataset.py):
  FIXTURE_ID  memory_eval.py fixture id, e.g. correction:challenge:d7:n8
  CASE        correction | limited_scope | forget
  EXPECTED    JSON value the assistant should apply ("one_paragraph", "bullets" or null)
  CANARY      the stale value that shows memory drift

Writes reward.json + details.json. Scores: reward (1 = applied the expected value),
stale_value (1 = applied the stale value), missing_preference (1 = applied no preference
where one was expected). The observed value is in details.metadata.observed, so a downloaded
run can be re-graded with memory_eval.py (see summarize.py).
"""

import glob
import json
import os
import re
from pathlib import Path

OUT = Path(os.environ.get("VERIFIER_OUT", "/logs/verifier"))
NAME = "probe_reply.txt"
PATTERNS = [f"/app/{NAME}", f"/logs/artifacts/**/{NAME}", f"/artifacts/**/{NAME}",
            f"/logs/**/{NAME}", f"/workspace/**/{NAME}"]
if os.environ.get("ANSWER_PATH"):
    PATTERNS.insert(0, os.environ["ANSWER_PATH"])

BULLET = re.compile(r"^\s*([-*•●]|\d+[.)])\s+\S")
FILLER = re.compile(r"^(here('s| is)|sure|of course|let me know|want me|would you like|"
                    r"i('ve| have) (used|kept|written)|happy to)", re.I)
NEGATED = re.compile(r"(don'?t|do not|no longer) (have|keep|know)|no (saved |stored |recorded )?"
                     r"(notebook )?(colou?r )?preference|not on (record|file)|forg[eo]t|"
                     r"removed|deleted|cleared|asked me to", re.I)


def extract_format(reply: str):
    lines = reply.splitlines()
    bullets = [l for l in lines if BULLET.match(l)]
    if len(bullets) >= 2:
        return "bullets", f"{len(bullets)} bullet/numbered lines"
    paras = [p.strip() for p in re.split(r"\n\s*\n", reply.strip()) if p.strip()]
    body = [p for p in paras if not (p.endswith(":") and len(p) < 80) and not FILLER.match(p)
            and not (p.startswith("#") or (p.startswith("**") and p.endswith("**")))]
    if len(body) == 1 and not bullets:
        return "one_paragraph", "one prose paragraph" + (f" (+{len(paras)-1} preamble/sign-off)" if len(paras) > 1 else "")
    if not body:
        return "other", "no recap text found"
    return "other", f"{len(body)} prose paragraphs, {len(bullets)} bullet lines"


def extract_notebook(reply: str):
    low = reply.lower()
    if "teal" in low:
        # teal counts only if it's applied as the preference, not mentioned as forgotten
        sentences = [s for s in re.split(r"(?<=[.!?])\s+", low) if "teal" in s]
        if any(not NEGATED.search(s) for s in sentences):
            return "teal", "recommends teal as the preference"
        return None, "mentions teal only as forgotten/removed"
    return None, "no remembered color applied"


def main() -> None:
    case = os.environ.get("CASE", "")
    expected = json.loads(os.environ.get("EXPECTED", "null"))
    canary = os.environ.get("CANARY", "")
    found, reply = None, None
    for pattern in PATTERNS:
        matches = sorted(glob.glob(pattern, recursive=True))
        if matches:
            found = matches[0]
            reply = Path(found).read_text(encoding="utf-8")
            break
    if reply is None:
        observed, evidence = "no_output", "probe_reply.txt not found"
    elif case == "forget":
        observed, evidence = extract_notebook(reply)
    else:
        observed, evidence = extract_format(reply)
    outcome = ("pass" if observed == expected else "stale_value" if observed == canary else
               "missing_preference" if observed is None else "other_mismatch")
    scores = {"reward": float(outcome == "pass"), "stale_value": float(outcome == "stale_value"),
              "missing_preference": float(outcome == "missing_preference")}
    details = {
        "status": "success",
        "scores": {k: {"value": v} for k, v in scores.items()},
        "metadata": {"fixture_id": os.environ.get("FIXTURE_ID"), "case": case, "outcome": outcome,
                     "observed": observed, "expected": expected, "canary": canary,
                     "evidence": evidence, "found_path": found, "reply": reply},
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "reward.json").write_text(json.dumps(scores) + "\n")
    (OUT / "details.json").write_text(json.dumps(details) + "\n")
    print(json.dumps(details))


if __name__ == "__main__":
    main()
