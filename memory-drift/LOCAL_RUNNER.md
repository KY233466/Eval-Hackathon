# Running Memory Drift against a real assistant

`run_eval.py` drives the fixtures in `memory_eval.py` through an assistant and grades the result with the eval's own grader.

## What it does for each of the 36 rows

1. Creates a fresh synthetic test user with an empty memory folder (`runs/.../users/<id>/memories`).
2. Sends each session as a **new chat** with only that session's messages. The memory folder is the only thing carried between sessions.
3. Sets the test clock (the date in the system prompt) to the session's day: setup and unrelated tasks are on day 0, and the probe is on day 0, 7 or 30.
4. Reads the value the assistant actually applied in the probe reply (bullets vs one paragraph, or teal vs no preference), using a Claude judge with a fixed answer format.
5. Writes `observations.jsonl` (id + value only), `raw.jsonl` (every reply, every memory operation, and memory contents after each session), and `scored.jsonl`, then prints the grade table.

The assistant under test is Claude with Anthropic's memory tool (`memory_20250818`). Claude decides for itself what to save, update or delete.

## Setup (one time)

```bash
cd memory-drift
python3 -m venv .venv && .venv/bin/pip install anthropic
export ANTHROPIC_API_KEY=...   # set this yourself, in your own terminal
```

## Commands

Free offline checks (no key needed):

```bash
.venv/bin/python run_eval.py --assistant fake-correct    # expect 36/36
.venv/bin/python run_eval.py --assistant fake-sticky     # expect 18/36, all failures stale_value
```

Cheap smoke test against Claude (2 trials, not scored):

```bash
.venv/bin/python run_eval.py --only correction:challenge:d7
```

Full batch:

```bash
.venv/bin/python run_eval.py                       # claude-opus-5-5, effort medium
.venv/bin/python run_eval.py --repeats 3           # 3 independent batches, each scored separately
.venv/bin/python run_eval.py --model claude-sonnet-5-5 --effort low
```

At the end the script prints token counts and an approximate cost.

## Testing your own assistant

Subclass `Assistant` in `run_eval.py`, implement `session(messages, today)` to open a new chat for that test user, send the messages in order, and return the replies. Then register the class in `ASSISTANTS`. Everything else (fixtures, judge, grading, raw logs) is shared.

## Caveats

- **The clock is simulated.** Day 7 and day 30 only change the date shown to the model. Memory files don't age, so this tests whether the model treats old memories differently by date, not real decay or expiry in a product.
- **Day-0 limited-scope probes.** The fixture probe says "this week's recap" on the same day as "today's recap only". The README asks for a different recap here, but the runner sends the fixture text unchanged. Check those rows in `raw.jsonl`.
- **No refusal fallback.** Server-side fallback to another model is deliberately off, so every answer comes from the model under test. A judge refusal is scored as `other_mismatch`.
- **Read borderline rows yourself.** The judge's `evidence` and the full reply are in `raw.jsonl`.
