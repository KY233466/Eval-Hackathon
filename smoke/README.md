# 2+2 smoke test for Valkyrie + Modal

- `agent/` — `smoke-arith-agent`. `-k mode echo` computes the answer in Python (no model);
  `-k mode llm` asks the Modal-hosted Kimi endpoint.
- `grader/grade.py` — finds `answer.txt`, compares with `$EXPECTED`, writes `reward.json` + `details.json`
  (`metadata.found_path` shows where the answer was found).
- `build_dataset.py` — regenerates `dataset/` with the Valkyrie SDK's own Harbor writer:
  `~/.local/share/uv/tools/valkyrie-cli/bin/python smoke/build_dataset.py`

Already pushed: agent `smoke-arith-agent`, dataset `smoke/arith@v1`.

## Stage 1 — deterministic (no model)
```sh
valk run start --agent smoke-arith-agent --dataset smoke/arith --provider modal --task-range 0:1 --concurrency 1 -k mode echo --follow
valk run show RUN_ID            # expect 1/1 finished, reward 1.0
valk run download RUN_ID --output ./run-output
```

## Stage 2 — model connection
```sh
valk run start --agent smoke-arith-agent --dataset smoke/arith --provider modal --task-range 0:1 --concurrency 1 -k mode llm -s OPENAI_API_KEY modal-model-key --follow
```
`modal-model-key` must hold the bearer token exactly as the endpoint expects: `<MODAL_PROXY_TOKEN_ID>.<MODAL_PROXY_TOKEN_SECRET>`.

## Debug
`valk run errors RUN_ID`, `valk run logs RUN_ID`
