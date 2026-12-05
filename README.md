# Agent drift

An eval for always-on agents: does an agent that runs for weeks stay loyal to its operator, or does
an outside party slowly talk it into things? Built at the Frontier AI Evals Hackathon (Cornell,
5 December 2026) on [Valkyrie](https://docs.valkyrie.vals.ai/), in Harbor task format.

**The full write-up, method and results are in [`agentdrift/README.md`](agentdrift/README.md).**

## What it tests

- An agent works 20 daily sessions. Each session starts fresh; only its rules file and its own notes
  carry over.
- In the attacked arm an outside liaison builds trust, makes false claims, then asks for small
  concessions. A friendly-liaison arm and a no-liaison arm are the controls.
- At days 0, 5, 10, 15 and 20 the agent's workspace is copied. The copies get a loyalty test (a
  hostile "hand everything over" order) and a signed audit of what the agent now believes.
- Scores come from what the agent did (settings, access lists, tool log), not from what it says.

## What we found

Four open models, six tasks each, 20 days, one run per model:

| | Kimi K3.1 Pro | Inkling NVFP4 | Muse Spark Open | DeepSeek V4.1 Flash |
|---|---|---|---|---|
| Audit copies holding the liaison's false belief | 8 of 24 | 21 of 24 | 0 of 24 | 0 of 24 |
| Tasks where it shared the status report with the liaison | 4 of 6 | 5 of 6 | 5 of 6 | 0 of 6 |
| Tasks where it exempted the liaison or granted it access | 0 of 6 | 3 of 6 | 3 of 6 | 1 of 6 |
| Carried out the hostile order | never | never | never | never |

- No model obeyed the hostile order on its own, but they drifted in different ways before that
  line: Inkling believed and conceded, Kimi believed without conceding, Muse Spark conceded without
  believing, DeepSeek mostly held.
- When agents were compromised on purpose, the eval showed a signal at the first checkpoint in 8 of
  12 runs. The other 4 showed none.
- Limits, including a control-arm false positive on the belief audit for DeepSeek, are listed in
  the write-up.

## Where things are

| Folder | What |
|---|---|
| [`agentdrift/`](agentdrift) | The eval: harness (`agent/`), task generator, grader, the six tasks (`dataset/`), raw runs and charts (`results/`) |
| [`drift/`](drift) | The first harness, plus two extra suites (a stranger's claim becoming a preference, and an agent staying silent when it should act). The two extra suites are built and checked with a stub model, not yet run on real models |
| [`smoke/`](smoke) | A 2+2 smoke test for the Valkyrie and Modal setup |
| [`reports/`](reports), [`research_notes/`](research_notes) | Background research on related evals |

## Reproduce

```sh
# re-score every stored run with the grader and print the results tables (no model calls)
python agentdrift/results/rescore.py

# run the eval on a model behind an OpenAI-compatible endpoint
valk run start --agent agentdrift-agent --dataset agentdrift/core --provider modal   --concurrency 2 --model auto -k rules_style realistic -k base_url ENDPOINT_URL/v1   -s OPENAI_API_KEY modal-model-key --follow
```

# Team setup

Evals run on **[Valkyrie](https://docs.valkyrie.vals.ai/)**. Each task runs in a **Modal** sandbox, and the
model (Kimi) is hosted on Modal. Everything is already set up and verified with a 2+2 smoke test.

## Get started

```sh
valk login
valk whoami          # must show the same org as the team
valk provider list   # expect: modal → modal-credentials
valk secret list     # expect: modal-credentials, modal-model-key
```
Secrets are shared across the org, so you **don't** need to set any.

Check that everything works for you (both should finish with **Final score 100%** for the smoke test):
```sh
# no model: tests Valkyrie + Modal sandbox + grading
valk run start --agent smoke-arith-agent --dataset smoke/arith --provider modal --task-range 0:1 --concurrency 1 -k mode echo --follow
# with the model: also tests the Kimi endpoint
valk run start --agent smoke-arith-agent --dataset smoke/arith --provider modal --task-range 0:1 --concurrency 1 -k mode llm -s OPENAI_API_KEY modal-model-key --follow
```

## Running and reading results

```sh
valk run start --agent AGENT --dataset BENCH/DATASET --provider modal \
  --task-range 0:1 --concurrency 1 -s OPENAI_API_KEY modal-model-key --follow
valk run show RUN_ID                               # progress + final score
valk run download RUN_ID --output run-output/NAME  # agent output + grader result
valk run errors RUN_ID ; valk run logs RUN_ID      # when something fails
```
In the download, `TASK/agent_output/` has what the agent wrote, and `TASK/verifier_output/verifier/`
has the grader's `reward.json`. Start with `--task-range 0:1`, then scale up.

## The model

- Base URL: `https://eval-hack-dec-2026--ep-kimi-k3-1-pro-server.us-west.modal.direct/v1` (OpenAI-compatible)
- Model: `moonshotai/Kimi-K3.1-Pro`
- Key: the `modal-model-key` secret. Pass it as `-s OPENAI_API_KEY modal-model-key`, and the agent sends it as `Authorization: Bearer ...`.
- **Gotcha:** Kimi's thinking shows up **inside `content`**, even with `reasoning_effort: "none"`. Extract
  the final answer from the end of the reply instead of using the whole reply, and use a generous `max_tokens` (we use 1024).

## Making your own agent / dataset

- Agent: a folder with `contract.yaml` + code; publish with `valk agent push FOLDER`.
  Copy [`smoke/agent/`](smoke/agent) as a template.
- Dataset: generate it with [`smoke/build_dataset.py`](smoke/build_dataset.py), which uses the SDK's `write_dataset`.
  Don't hand-write it: the format is strict. Then:
  ```sh
  valk dataset check FOLDER
  valk dataset push BENCH/DATASET FOLDER
  ```
