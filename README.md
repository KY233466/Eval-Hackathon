# Eval-Hackathon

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
