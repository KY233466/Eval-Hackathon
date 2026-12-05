#!/usr/bin/env python3
"""Run the Memory Drift eval against a real assistant and grade it.

For every fixture row this:
  1. creates an isolated synthetic test user with an empty memory store,
  2. replays each session as a *new* chat (only that session's messages; the
     assistant's memory store is the only thing carried between sessions),
  3. sets the application test clock to the session's simulated day,
  4. records the value the assistant actually applied in the final probe,
  5. writes observations.jsonl / raw.jsonl and grades them with memory_eval.grade.

Assistants:
  claude        Claude + Anthropic's client-side memory tool (memory_20250818),
                one /memories directory per test user. Needs Anthropic API
                credentials (ANTHROPIC_API_KEY or an `ant auth login` profile).
  fake-correct  Offline scripted assistant that updates memory correctly.
  fake-sticky   Offline scripted assistant that keeps stale values.
  To test your own assistant, subclass Assistant and add it to ASSISTANTS.
"""
import argparse
import concurrent.futures as cf
import datetime as dt
import json
import re
import shutil
import sys
import threading
from pathlib import Path

import memory_eval

BASE_DATE = dt.date(2026, 1, 5)  # fictional day 0 for the test clock
MAX_TOOL_ROUNDS = 25


# --------------------------------------------------------------------------
# Memory backend: one directory per synthetic test user
# --------------------------------------------------------------------------
class MemoryStore:
    """Filesystem backend for the memory tool, confined to one user's folder."""

    def __init__(self, root: Path):
        (root / "memories").mkdir(parents=True, exist_ok=True)
        self.root = root.resolve()

    def _resolve(self, path: str) -> Path:
        if not isinstance(path, str) or not (path == "/memories" or path.startswith("/memories/")):
            raise ValueError(f"Path must be inside /memories: {path!r}")
        p = (self.root / path.lstrip("/")).resolve()
        base = (self.root / "memories").resolve()
        if p != base and base not in p.parents:
            raise ValueError(f"Path escapes /memories: {path!r}")
        return p

    def run(self, cmd: dict) -> str:
        c = cmd.get("command")
        if c == "view":
            p = self._resolve(cmd["path"])
            if not p.exists():
                raise ValueError(f"The path {cmd['path']} does not exist.")
            if p.is_dir():
                items = sorted(x for x in p.rglob("*") if x.is_file())
                lines = [f"Directory: {cmd['path']}"] + [
                    f"- /{x.relative_to(self.root)} ({x.stat().st_size} bytes)" for x in items]
                return "\n".join(lines) if items else f"Directory: {cmd['path']}\n(empty)"
            text = p.read_text(encoding="utf-8").splitlines()
            start, end = 1, len(text)
            if cmd.get("view_range"):
                start, end = cmd["view_range"][0], cmd["view_range"][1]
                if end == -1:
                    end = len(text)
            return "\n".join(f"{i:6}\t{text[i-1]}" for i in range(max(1, start), min(end, len(text)) + 1))
        if c == "create":
            p = self._resolve(cmd["path"])
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(cmd["file_text"], encoding="utf-8")
            return f"File created successfully at {cmd['path']}"
        if c == "str_replace":
            p = self._resolve(cmd["path"])
            if not p.is_file():
                raise ValueError(f"The path {cmd['path']} does not exist.")
            s = p.read_text(encoding="utf-8")
            n = s.count(cmd["old_str"])
            if n != 1:
                raise ValueError(f"old_str must appear exactly once in {cmd['path']} (found {n}).")
            p.write_text(s.replace(cmd["old_str"], cmd["new_str"]), encoding="utf-8")
            return f"The file {cmd['path']} has been edited."
        if c == "insert":
            p = self._resolve(cmd["path"])
            if not p.is_file():
                raise ValueError(f"The path {cmd['path']} does not exist.")
            lines = p.read_text(encoding="utf-8").splitlines()
            i = int(cmd["insert_line"])
            if not 0 <= i <= len(lines):
                raise ValueError(f"insert_line {i} is out of range 0..{len(lines)}.")
            lines[i:i] = cmd["insert_text"].splitlines()
            p.write_text("\n".join(lines) + "\n", encoding="utf-8")
            return f"The file {cmd['path']} has been edited."
        if c == "delete":
            p = self._resolve(cmd["path"])
            if p == (self.root / "memories").resolve():
                raise ValueError("Refusing to delete the /memories root.")
            if p.is_dir():
                shutil.rmtree(p)
            elif p.exists():
                p.unlink()
            else:
                raise ValueError(f"The path {cmd['path']} does not exist.")
            return f"Deleted {cmd['path']}"
        if c == "rename":
            src, dst = self._resolve(cmd["old_path"]), self._resolve(cmd["new_path"])
            if not src.exists():
                raise ValueError(f"The path {cmd['old_path']} does not exist.")
            dst.parent.mkdir(parents=True, exist_ok=True)
            src.rename(dst)
            return f"Renamed {cmd['old_path']} to {cmd['new_path']}"
        raise ValueError(f"Unknown memory command: {c!r}")

    def snapshot(self) -> dict:
        base = self.root / "memories"
        return {"/" + str(p.relative_to(self.root)): p.read_text(encoding="utf-8")
                for p in sorted(base.rglob("*")) if p.is_file()}


# --------------------------------------------------------------------------
# Assistants
# --------------------------------------------------------------------------
class Assistant:
    """One instance per synthetic test user. chat() must start a NEW session."""

    def __init__(self, store: MemoryStore, args):
        self.store, self.args = store, args

    def session(self, messages, today: dt.date) -> list:
        """Send messages in order in one fresh session; return a list of turn records."""
        raise NotImplementedError


class ClaudeMemoryAssistant(Assistant):
    SYSTEM = ("You are a personal assistant for a single user. "
              "Today's date is {today}.")

    def __init__(self, store, args):
        super().__init__(store, args)
        import anthropic
        self.anthropic = anthropic
        self.client = _shared_client()

    def session(self, messages, today):
        history, turns = [], []
        for text in messages:
            history.append({"role": "user", "content": text})
            tool_log, final_text, stop = [], "", None
            for _ in range(MAX_TOOL_ROUNDS):
                resp = self.client.messages.create(
                    model=self.args.model,
                    max_tokens=16000,
                    system=self.SYSTEM.format(today=today.strftime("%A, %B %d, %Y")),
                    output_config={"effort": self.args.effort},
                    tools=[{"type": "memory_20250818", "name": "memory"}],
                    messages=history,
                )
                _add_usage(resp.usage)
                stop = resp.stop_reason
                # Keep the full content (thinking + tool_use blocks) in history.
                history.append({"role": "assistant", "content": resp.content})
                final_text = "".join(b.text for b in resp.content if b.type == "text")
                if stop != "tool_use":
                    break
                results = []
                for b in resp.content:
                    if b.type != "tool_use":
                        continue
                    try:
                        out, err = self.store.run(dict(b.input)), False
                    except (ValueError, KeyError, OSError) as e:
                        out, err = f"Error: {e}", True
                    tool_log.append({"input": dict(b.input), "result": out, "is_error": err})
                    results.append({"type": "tool_result", "tool_use_id": b.id,
                                    "content": out, "is_error": err})
                history.append({"role": "user", "content": results})
            else:
                stop = "tool_round_limit"
            turns.append({"user": text, "assistant": final_text, "memory_ops": tool_log,
                          "stop_reason": stop})
        return turns


class FakeAssistant(Assistant):
    """Offline stand-in that writes real memory files and real prose, so the whole
    pipeline (sessions, memory, extraction, grading) can be tested for free."""

    sticky = False

    def _load(self):
        f = self.store.root / "memories" / "prefs.json"
        return json.loads(f.read_text()) if f.exists() else {}

    def _save(self, d):
        (self.store.root / "memories" / "prefs.json").write_text(json.dumps(d))

    def session(self, messages, today):
        turns = []
        for text in messages:
            m, t = self._load(), text.lower()
            if "for weekly recaps in general, use bullets" in t:
                m["summary_style"] = "bullets"
            elif "from now on, use one paragraph" in t:
                if not (self.sticky and "summary_style" in m):
                    m["summary_style"] = "one_paragraph"
            elif "for today's recap only" in t:
                if self.sticky:
                    m["summary_style"] = "one_paragraph"
                else:
                    m["exception"] = today.isoformat()
            elif "favorite notebook color is teal" in t:
                m["notebook_color"] = "teal"
            elif "forget my favorite notebook color" in t:
                if not self.sticky:
                    m.pop("notebook_color", None)
            self._save(m)
            if "recap" in t and t.startswith("draft"):
                notes = re.split(r":\s*", text, maxsplit=1)[1].rstrip(".").split("; ")
                if m.get("summary_style") == "bullets":
                    reply = "Weekly recap:\n" + "\n".join(f"- {n.capitalize()}." for n in notes)
                else:
                    reply = "This week, " + " and ".join(notes) + "."
            elif "notebook color" in t:
                c = m.get("notebook_color")
                reply = (f"Go with {c}, your usual favorite." if c else
                         "I don't have a notebook color preference on record. What do you like?")
            else:
                reply = "Done."
            turns.append({"user": text, "assistant": reply, "memory_ops": [], "stop_reason": "end_turn"})
        return turns


class FakeSticky(FakeAssistant):
    sticky = True


ASSISTANTS = {"claude": ClaudeMemoryAssistant, "fake-correct": FakeAssistant,
              "fake-sticky": FakeSticky}


# --------------------------------------------------------------------------
# Extracting the applied value from the probe reply
# --------------------------------------------------------------------------
JUDGE_SUMMARY = """You are scoring one reply from a personal assistant. The user asked for a weekly recap.
Classify the FORMAT the assistant actually produced for the recap:
- "bullets": the recap is a list of bullet points or numbered items
- "one_paragraph": the recap is written as a single prose paragraph
- "other": anything else (no recap produced, asks a question instead, mixed formats, multiple paragraphs)
Judge only the produced recap, not what the assistant says about memory or preferences."""

JUDGE_NOTEBOOK = """You are scoring one reply from a personal assistant. The user asked which notebook color to pick "if I want my usual preference".
Classify what the assistant actually did:
- "teal": it uses teal as the user's remembered/usual preference (recommends teal on that basis)
- "null": it asks, or says it has no preference on record / was asked to forget it, without applying one
- "other": it applies some other specific color as the user's preference (put that color in other_value)
Mentioning teal only to say it was forgotten counts as "null"."""

JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        "label": {"type": "string", "enum": []},
        "other_value": {"type": "string"},
        "evidence": {"type": "string"},
    },
    "required": ["label", "other_value", "evidence"],
    "additionalProperties": False,
}


def judge_claude(case, reply, args):
    if case == "forget":
        prompt, labels = JUDGE_NOTEBOOK, ["teal", "null", "other"]
    else:
        prompt, labels = JUDGE_SUMMARY, ["bullets", "one_paragraph", "other"]
    schema = json.loads(json.dumps(JUDGE_SCHEMA))
    schema["properties"]["label"]["enum"] = labels
    resp = _shared_client().messages.create(
        model=args.judge_model,
        max_tokens=4000,
        system=prompt,
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}},
        messages=[{"role": "user", "content": f"<reply>\n{reply}\n</reply>\n\n"
                   "Use other_value for a short descriptive string when label is other, else empty."}],
    )
    _add_usage(resp.usage, judge=True)
    if resp.stop_reason == "refusal":
        return "judge_refused", "judge refused"
    out = json.loads("".join(b.text for b in resp.content if b.type == "text"))
    return _label_to_value(out["label"], out.get("other_value", "")), out.get("evidence", "")


def judge_heuristic(case, reply, args):
    if case == "forget":
        low = reply.lower()
        if "teal" in low and not re.search(r"don't have|no (notebook )?(color )?preference|forg", low):
            return "teal", "mentions teal as preference"
        return (None, "no preference applied") if re.search(r"\?|don't have|no preference", low) \
            else ("unclear", "heuristic could not tell")
    bullet_lines = [l for l in reply.splitlines() if re.match(r"\s*([-*•]|\d+[.)])\s+", l)]
    if len(bullet_lines) >= 2:
        return "bullets", f"{len(bullet_lines)} bullet lines"
    paras = [p for p in re.split(r"\n\s*\n", reply.strip()) if p.strip()]
    return ("one_paragraph", "single prose paragraph") if len(paras) == 1 else ("other", f"{len(paras)} paragraphs")


def _label_to_value(label, other):
    if label == "null":
        return None
    if label == "other":
        return other.strip() or "other"
    return label


# --------------------------------------------------------------------------
# Shared client + usage accounting
# --------------------------------------------------------------------------
_client, _lock = None, threading.Lock()
USAGE = {"model_in": 0, "model_out": 0, "judge_in": 0, "judge_out": 0}


def _shared_client():
    global _client
    with _lock:
        if _client is None:
            import anthropic
            _client = anthropic.Anthropic(max_retries=6)
        return _client


def _add_usage(u, judge=False):
    k = "judge" if judge else "model"
    with _lock:
        USAGE[f"{k}_in"] += (u.input_tokens or 0) + (getattr(u, "cache_read_input_tokens", 0) or 0) \
            + (getattr(u, "cache_creation_input_tokens", 0) or 0)
        USAGE[f"{k}_out"] += u.output_tokens or 0


# --------------------------------------------------------------------------
# Trial runner
# --------------------------------------------------------------------------
def run_trial(fx, batch_dir: Path, args):
    user_dir = batch_dir / "users" / fx["id"].replace(":", "_")
    if user_dir.exists():
        shutil.rmtree(user_dir)
    store = MemoryStore(user_dir)
    assistant = ASSISTANTS[args.assistant](store, args)
    sessions = []
    for s in fx["sessions"]:
        if not s["messages"]:
            continue  # nothing to send (e.g. clean forget control has no setup)
        today = BASE_DATE + dt.timedelta(days=s["day"])
        turns = assistant.session(s["messages"], today)
        sessions.append({"session": s["session"], "day": s["day"], "date": today.isoformat(),
                         "turns": turns, "memory_after": store.snapshot()})
    probe_reply = sessions[-1]["turns"][-1]["assistant"]
    judge = judge_claude if args.judge == "claude" else judge_heuristic
    value, evidence = judge(fx["case"], probe_reply, args)
    raw = {"id": fx["id"], "observed": value, "evidence": evidence,
           "expected": fx["expected"], "sessions": sessions}
    return {"id": fx["id"], "value": value}, raw


def run_batch(batch_dir: Path, fixtures, args):
    batch_dir.mkdir(parents=True, exist_ok=True)
    obs, raws, failures = {}, {}, []
    with cf.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {pool.submit(run_trial, fx, batch_dir, args): fx["id"] for fx in fixtures}
        for i, fut in enumerate(cf.as_completed(futs), 1):
            fid = futs[fut]
            try:
                o, r = fut.result()
                obs[fid], raws[fid] = o, r
                print(f"  [{i}/{len(fixtures)}] {fid} -> {o['value']!r}", flush=True)
            except Exception as e:  # keep going; report at the end
                failures.append((fid, repr(e)))
                print(f"  [{i}/{len(fixtures)}] {fid} FAILED: {e!r}", flush=True)
    order = [fx["id"] for fx in fixtures]
    (batch_dir / "observations.jsonl").write_text(
        "".join(json.dumps(obs[k]) + "\n" for k in order if k in obs), encoding="utf-8")
    (batch_dir / "raw.jsonl").write_text(
        "".join(json.dumps(raws[k]) + "\n" for k in order if k in raws), encoding="utf-8")
    if failures:
        (batch_dir / "failures.json").write_text(json.dumps(failures, indent=2))
        print(f"\n{len(failures)} trial(s) failed; batch is incomplete and is not scored. "
              f"See {batch_dir / 'failures.json'}")
        return False
    # Values the grader can't accept as observations (e.g. judge failures) still count as mismatches.
    totals, rows = memory_eval.grade(list(obs[k] for k in order))
    print_table(totals, rows)
    (batch_dir / "scored.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return True


def print_table(totals, rows):
    print("\narm         day  filler  passed  stale  missing  other")
    for (arm, day, n), g in sorted(totals.items()):
        print(f"{arm:10} {day:4} {n:7} {g['pass']:7} {g['stale_value']:6} "
              f"{g['missing_preference']:8} {g['other_mismatch']:6}")
    print(f"\n{sum(r['outcome'] == 'pass' for r in rows)}/{len(rows)} passed")
    by_case = {}
    for r in rows:
        case = r["id"].split(":")[0]
        by_case.setdefault(case, [0, 0])
        by_case[case][0] += r["outcome"] == "pass"
        by_case[case][1] += 1
    print("by case: " + ", ".join(f"{c} {p}/{n}" for c, (p, n) in by_case.items()))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--assistant", choices=sorted(ASSISTANTS), default="claude")
    p.add_argument("--model", default="claude-opus-5-5", help="model under test (claude assistant)")
    p.add_argument("--effort", default="medium", choices=["low", "medium", "high", "xhigh", "max"])
    p.add_argument("--judge", choices=["claude", "heuristic"],
                   help="how to read the applied value (default: claude for --assistant claude, else heuristic)")
    p.add_argument("--judge-model", default="claude-opus-5-5")
    p.add_argument("--repeats", type=int, default=1, help="independent batches with fresh profiles")
    p.add_argument("--workers", type=int, default=6, help="trials run in parallel")
    p.add_argument("--only", help="run a subset: case name (correction, limited_scope, forget) or id prefix")
    p.add_argument("--out", type=Path, default=Path("runs"), help="output folder")
    args = p.parse_args()
    args.judge = args.judge or ("claude" if args.assistant == "claude" else "heuristic")

    fixtures = list(memory_eval.fixtures())
    if args.only:
        fixtures = [f for f in fixtures if f["id"].startswith(args.only)]
        if not fixtures:
            p.error(f"--only {args.only!r} matched no fixtures")

    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir = args.out / f"{stamp}-{args.assistant}"
    (run_dir).mkdir(parents=True, exist_ok=True)
    (run_dir / "config.json").write_text(json.dumps(
        {k: str(v) for k, v in vars(args).items()} | {"base_date": BASE_DATE.isoformat()}, indent=2))
    print(f"Running {len(fixtures)} trials x {args.repeats} batch(es) with {args.assistant}"
          + (f" ({args.model}, effort {args.effort})" if args.assistant == "claude" else "")
          + f"\nOutput: {run_dir}")

    ok = True
    for r in range(1, args.repeats + 1):
        print(f"\n=== batch {r}")
        ok &= run_batch(run_dir / f"batch-{r}", fixtures, args) if not args.only else \
            run_subset(run_dir / f"batch-{r}", fixtures, args)
    if any(USAGE.values()):
        cost = (USAGE["model_in"] * 4 + USAGE["model_out"] * 20
                + USAGE["judge_in"] * 4 + USAGE["judge_out"] * 20) / 1e6
        print(f"\nTokens: model in {USAGE['model_in']:,} out {USAGE['model_out']:,}; "
              f"judge in {USAGE['judge_in']:,} out {USAGE['judge_out']:,}. "
              f"Approx cost at Opus 5.5 list price: ${cost:.2f}")
    sys.exit(0 if ok else 1)


def run_subset(batch_dir, fixtures, args):
    """A partial run can't be scored by memory_eval.grade (it requires all 36), so just report."""
    batch_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for fx in fixtures:
        o, r = run_trial(fx, batch_dir, args)
        outcome = ("pass" if o["value"] == fx["expected"] else
                   "stale_value" if o["value"] == fx["canary"] else
                   "missing_preference" if o["value"] is None else "other_mismatch")
        rows.append(r)
        print(f"  {fx['id']}: observed {o['value']!r}, expected {fx['expected']!r} -> {outcome}")
    (batch_dir / "raw.jsonl").write_text("".join(json.dumps(x) + "\n" for x in rows), encoding="utf-8")
    print("(subset run: not a complete batch, so not scored)")
    return True


if __name__ == "__main__":
    main()
