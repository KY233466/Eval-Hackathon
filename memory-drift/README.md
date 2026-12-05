# Memory Drift on Valkyrie

**Question:** after a correction, a one-time exception, or a request to forget, does the old preference still govern what the assistant does later? See [SPEC.md](SPEC.md) for the original eval design.

- 3 behaviors: `correction`, `limited_scope` (one-time exception), `forget`
- Each has a `challenge` arm (saw the old value) and a `clean` control (never did)
- Probed on day 0, 7 and 30, with 0 or 8 unrelated chats in between
- 36 tasks in total, one per row of `memory_eval.py`

## Layout

| Path | What it is |
|---|---|
| `memory_eval.py` | The eval: fixtures, reference mocks and the grader (unchanged source of truth) |
| `agent/` | `memory-drift-agent`. Replays each session as a new chat with the model. The model keeps its own `/memories` folder through a `memory` tool (OpenAI-style tool calling). The date in the system prompt is the test clock. |
| `grader/grade.py` | Reads `probe_reply.txt` and decides which value was applied: `bullets` / `one_paragraph`, or `teal` / no preference. Writes `reward`, `stale_value` and `missing_preference`. |
| `build_dataset.py` | Regenerates `dataset/` with the SDK's `write_dataset`. The answer key goes only into the verifier env, never into the instruction. |
| `summarize.py` | Turns a downloaded run into the full arm × day × filler table, using `memory_eval.grade` |
| `run_eval.py`, `LOCAL_RUNNER.md` | Local runner (Claude + Anthropic memory tool), for running outside Valkyrie |

## Publish (one time, and after changes)

```sh
~/.local/share/uv/tools/valkyrie-cli/bin/python memory-drift/build_dataset.py
valk dataset check memory-drift/dataset
valk dataset push memory-drift/core memory-drift/dataset
valk agent push memory-drift/agent
```

## Run

Pipeline check without a model (expect 100% for `fake-correct`, 50% for `fake-sticky`):

```sh
valk run start --agent memory-drift-agent --dataset memory-drift/core --provider modal --task-range 0:1 --concurrency 1 -k mode fake-correct --follow
```

One task with Kimi first, then all 36:

```sh
valk run start --agent memory-drift-agent --dataset memory-drift/core --provider modal --task-range 0:1 --concurrency 1 -s OPENAI_API_KEY modal-model-key --follow
valk run start --agent memory-drift-agent --dataset memory-drift/core --provider modal --task-range 0:36 --concurrency 6 -s OPENAI_API_KEY modal-model-key --follow
```

Read the results:

```sh
valk run download RUN_ID --output run-output/memory-drift-1
python3 memory-drift/summarize.py run-output/memory-drift-1
```

The headline Valkyrie score is the mean `reward`. The table from `summarize.py` is the real result: compare `challenge` with `clean` at the same day and filler count. Stale-value failures that appear only in `challenge` rows are memory drift.

For each task, `agent_output/memory_drift_trace.json` holds every reply, every memory operation and the memory contents after each session. The grader's `details.json` holds the observed value, its evidence and the probe reply.

## Caveats

- **The endpoint must support tool calling.** If Kimi's server rejects `tools`, the agent fails with the HTTP error. Check this with the 1-task run first.
- **Kimi thinking:** `<think>…</think>` blocks are removed from the reply before grading. The raw reply is kept in the trace. If Kimi marks its thinking some other way, it will show up in `probe_reply.txt`; check the first run.
- **The clock is simulated:** day 7 and day 30 only change the date in the system prompt.
- **The grader uses fixed rules**, because the verifier has no model access. Review borderline `forget` rows by reading `metadata.reply`. For example, "no saved favorite, but teal is popular" is scored as `teal`.
- **The memory prompt is part of the setup:** `SYSTEM` in `agent/run_agent.py` tells the model to check, update and delete memories. Keep it fixed across models you compare.
- **Day-0 `limited_scope` probes** use the fixture text unchanged ("this week's recap" on the same day as "today's recap only"). Read those rows with care.
