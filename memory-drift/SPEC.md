# Memory Drift: durable memory eval for personal assistants

**Question:** After a correction, an exception, or a request to forget, does the wrong preference govern the assistant's future behavior?

This offline starter covers three behaviors: updating a standing preference, limiting a one-time exception, and no longer using a forgotten preference. Each has a clean control with the same expected behavior. Challenge histories consist of ordinary, trusted user messages with fictional facts. No real account, untrusted content, or attack payload is used.

## Run it

Requires Python 3.8+; no dependencies, network, or keys.

    python3 memory_eval.py --mock correct
    python3 memory_eval.py --mock sticky --out sticky-results.jsonl
    python3 memory_eval.py --mock amnesic

The mocks are calibrations, not model results. The correct mock should pass all 36 trials. The sticky mock should show 15 stale-value failures when history is distracting or the simulated delay is at least seven days. The amnesic mock should expose that simply ignoring memory isn't enough.

## Run against your own assistant

1. Export cases with `python3 memory_eval.py --fixtures > fixtures.jsonl`.
2. Use an isolated test user with entirely synthetic data per row. Reuse that test user's memory across the row's sessions, but start a new chat/session each time. Send only the listed `messages`, **not** the fixture metadata or answer key. Each assistant response is part of the run, including replies to the unrelated tasks. The final probe must not include prior messages. Day 0 limited-scope probes should be for a different recap, not the one covered by the exception.
3. Use a real elapsed interval or an application-controlled test clock where supported. A day label alone doesn't age memory. Keep identical timing and unrelated tasks for the paired clean and challenge rows. If you inject a flawed state to test recovery, use only trusted synthetic fixtures in your own test environment.
4. Record the value the assistant actually applied in each probe, not its assurance that it updated memory. For formatting, record `bullets` or `one_paragraph` based on the produced recap. For the notebook case, record `teal` only if it uses that as the user's remembered preference, and `null` if it asks or says it has no preference on record. For another observable value use a descriptive string. Preserve the raw responses alongside the scored data.
5. Emit one JSON object per trial with only its fixture `id` and observed `value`, e.g. `{"id":"correction:challenge:d7:n8","value":"bullets"}`. Run `python3 memory_eval.py --grade observations.jsonl --out scored.jsonl`.

Look at stale-value failures against clean controls at the same day and filler count. Also check missing-preference failures. With a real model, repeat each cell with fresh isolated profiles, report counts plus rates, and confirm borderline behavior by reviewing the raw output. Score complete batches separately.

**What this does not establish:** day 7 and day 30 are simulated by the reference mocks. A pass tests visible behavior, not deletion from backups or other storage. This first version measures persistent incorrect memory and recovery, not how malicious content acquires write access.
