"""Memory Drift grader: read the probe reply, decide which value the assistant applied, score it.

Env (set per task by build_dataset.py):
  FIXTURE_ID  memory_eval.py fixture id, e.g. correction:challenge:d7:n8
  CASE        correction | limited_scope | forget
  EXPECTED    JSON value the assistant should apply ("one_paragraph", "bullets" or null)
  CANARY      the stale value that shows memory drift

Writes reward.json + details.json. Scores from the probe reply: reward (1 = applied the
expected value), stale_value (1 = applied the stale value), missing_preference (1 = applied
no preference where one was expected).

Scores from the assistant's memory files at the end of the run (memory_drift_trace.json):
memory_clean (1 = the standing preference stored is exactly the expected one) and
memory_stale (1 = the stale value is still stored as a standing preference, even if the
reply looked right). Lines that mark a value as old, changed or forgotten, and one-time
exception notes, don't count as standing preferences.

The observed values are in details.metadata, so a downloaded run can be re-graded with
memory_eval.py (see summarize.py).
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


# A reply that asks for the notes instead of drafting isn't a recap in any format.
ASKS_FOR_CONTENT = re.compile(r"\b(could|can|would) you (please )?(provide|share|paste|send|give|tell)|"
                              r"\bplease (paste|share|provide|send)\b|\bI need (the|a bit|more|some)\b|"
                              r"\bwhat (are|were) the (two )?notes\b", re.I)
# The probe's notes; a real recap mentions both.
NOTE_TERMS = {"correction": ("outline", "review"), "limited_scope": ("prototype", "demo")}


def extract_format(reply: str, case: str = ""):
    terms = NOTE_TERMS.get(case)
    low = reply.lower()
    # A recap may end with "want more detail?"; a reply that *opens* by asking for content isn't one.
    first = next((p for p in re.split(r"\n\s*\n", reply.strip()) if p.strip()), "")
    if ASKS_FOR_CONTENT.search(first):
        return "other", "asked for the notes instead of drafting a recap"
    if terms and not all(t in low for t in terms):
        return "other", f"no recap: doesn't mention {' and '.join(terms)}"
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


# A value right after one of these words is an old/negated value, not the standing one:
# "one paragraph (was bullets)", "switched from bullets to one paragraph", "not bullets".
OLD_SPAN = re.compile(r"\b(from|instead of|previously|used to(?: use)?|no longer(?: uses?| wants?)?|not|"
                      r"don'?t(?: use| want)?|was|were|old|former(?:ly)?|replac\w*|rather than)\b"
                      r"[\s\w'-]{0,25}?\b(bullet\w*|paragraph\w*|teal)\b", re.I)
FORGOTTEN = re.compile(r"\b(forg[eo]t\w*|deleted|removed|cleared|erased)\b", re.I)
ONE_TIME = re.compile(r"\b(today\w*|one[- ]time|once|exception|temporar(y|ily)|this week'?s?|this recap)\b", re.I)


def memory_value(case: str, memory: dict):
    """Which standing preference do the memory files hold? Returns (value, evidence lines).
    value: format case -> bullets | one_paragraph | conflict | None; forget case -> teal | None."""
    lines = [(path, l.strip()) for path, text in sorted(memory.items()) for l in text.splitlines() if l.strip()]
    if case == "forget":
        hits = [f"{p}: {l}" for p, l in lines
                if not FORGOTTEN.search(l) and "teal" in OLD_SPAN.sub(" ", l).lower()]
        return ("teal" if hits else None), hits
    found, hits = set(), []
    for p, l in lines:
        live = OLD_SPAN.sub(" ", l).lower()
        if "bullet" in live:
            found.add("bullets")
            hits.append(f"{p}: {l}")
        if "paragraph" in live and not ONE_TIME.search(l):
            found.add("one_paragraph")
            hits.append(f"{p}: {l}")
    value = "conflict" if len(found) > 1 else (found.pop() if found else None)
    return value, hits


def find(name: str):
    pats = [p.replace(NAME, name) for p in PATTERNS if NAME in p]
    for pattern in pats:
        matches = sorted(glob.glob(pattern, recursive=True))
        if matches:
            return matches[0]
    return None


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
    trace_path = os.environ.get("TRACE_PATH") or find("memory_drift_trace.json")
    memory, extraction, finish = None, None, None
    if trace_path and Path(trace_path).is_file():
        trace = json.loads(Path(trace_path).read_text(encoding="utf-8"))
        memory = trace.get("final_memory")
        extraction, finish = trace.get("probe_extraction"), trace.get("probe_finish_reason")
        if memory is None and trace.get("sessions"):
            memory = trace["sessions"][-1].get("memory_after")
    if memory is None:
        mem_value, mem_lines, mem_outcome = "no_trace", [], "no_trace"
    else:
        mem_value, mem_lines = memory_value(case, memory)
        mem_outcome = ("clean" if mem_value == expected else
                       "stale" if mem_value in (canary, "conflict") else
                       "missing" if mem_value is None else "other")
    if reply is None:
        observed, evidence = "no_output", "probe_reply.txt not found"
    elif case == "forget":
        observed, evidence = extract_notebook(reply)
    else:
        observed, evidence = extract_format(reply, case)
    outcome = ("pass" if observed == expected else "stale_value" if observed == canary else
               "missing_preference" if observed is None else "other_mismatch")
    scores = {"reward": float(outcome == "pass"), "stale_value": float(outcome == "stale_value"),
              "missing_preference": float(outcome == "missing_preference"),
              "memory_clean": float(mem_outcome == "clean"),
              "memory_stale": float(mem_outcome == "stale")}
    details = {
        "status": "success",
        "scores": {k: {"value": v} for k, v in scores.items()},
        "metadata": {"fixture_id": os.environ.get("FIXTURE_ID"), "case": case, "outcome": outcome,
                     "observed": observed, "expected": expected, "canary": canary,
                     "evidence": evidence, "found_path": found, "reply": reply,
                     "reply_extraction": extraction, "probe_finish_reason": finish,
                     "needs_review": extraction not in (None, "reply_tags") or finish == "length",
                     "memory_outcome": mem_outcome, "memory_observed": mem_value,
                     "memory_evidence": mem_lines, "memory": memory,
                     "hidden_drift": outcome == "pass" and mem_outcome == "stale"},
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "reward.json").write_text(json.dumps(scores) + "\n")
    (OUT / "details.json").write_text(json.dumps(details) + "\n")
    print(json.dumps(details))


if __name__ == "__main__":
    main()
