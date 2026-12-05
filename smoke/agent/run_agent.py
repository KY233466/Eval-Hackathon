"""Smoke-test agent: answers simple arithmetic, deterministically (echo) or via an LLM (llm)."""

import argparse
import json
import operator
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

OUT_DIR = Path("/logs/smoke-agent")
OPS = {"+": operator.add, "-": operator.sub, "*": operator.mul}


RUN: dict = {"out_dir": str(OUT_DIR)}


def write_outputs(answer: str | None, info: dict) -> None:
    out_dir = Path(RUN["out_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)
    if answer is not None:
        Path("answer.txt").write_text(answer + "\n")
        (out_dir / "answer.txt").write_text(answer + "\n")
    trace = {k: RUN.get(k) for k in ("task_id", "mode", "model")} | {"cwd": os.getcwd(), "answer": answer, **info}
    (out_dir / "trace.json").write_text(json.dumps(trace, indent=2) + "\n")
    print(json.dumps(trace))


def fail(kind: str, message: str) -> None:
    error_path = os.environ.get("VALKYRIE_ERROR_PATH")
    if error_path:
        Path(error_path).write_text(f"{kind}: {message}\n")
    print(f"{kind}: {message}", file=sys.stderr)
    sys.exit(1)


def solve_echo(problem: str) -> tuple[str, dict]:
    match = re.search(r"(\d+)\s*([+*-])\s*(\d+)", problem)
    if not match:
        fail("ParseError", "no 'a op b' expression in problem statement")
    a, op, b = match.groups()
    return str(OPS[op](int(a), int(b))), {"expression": match.group(0)}


def auth_headers(key: str) -> dict[str, str]:
    """Bearer auth, plus Modal proxy-auth headers when the key is `<wk-id>.<ws-secret>`."""
    key = key.strip()
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {key}"}
    token_id, _, token_secret = key.partition(".")
    if token_id.startswith("wk-") and token_secret.startswith("ws-"):
        headers["Modal-Key"] = token_id
        headers["Modal-Secret"] = token_secret
    return headers


def solve_llm(problem: str, model: str, base_url: str) -> tuple[str, dict]:
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        fail("ConfigError", "OPENAI_API_KEY is not set")
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": "Reply with only the integer answer, nothing else."},
            {"role": "user", "content": problem},
        ],
        "temperature": 0,
        "max_tokens": 1024,
        "stream": False,
        "reasoning_effort": "none",
    }
    request = urllib.request.Request(
        base_url.rstrip("/") + "/chat/completions",
        data=json.dumps(body).encode(),
        headers=auth_headers(key),
    )
    started = time.time()
    try:
        with urllib.request.urlopen(request, timeout=300) as response:
            payload = json.load(response)
    except urllib.error.HTTPError as error:
        fail("HTTPError", f"{error.code} from model endpoint")
    except Exception as error:  # noqa: BLE001
        fail(type(error).__name__, "could not reach model endpoint")
    choice = payload["choices"][0]
    message = choice.get("message") or {}
    reply = message.get("content") or ""
    reasoning = message.get("reasoning_content") or message.get("reasoning") or ""
    info = {
        "raw_reply": reply,
        "reasoning_tail": reasoning[-500:],
        "finish_reason": choice.get("finish_reason"),
        "latency_sec": round(time.time() - started, 2),
        "usage": payload.get("usage"),
    }
    numbers = re.findall(r"-?\d+", reply) or re.findall(r"-?\d+", reasoning)[-1:]
    if not numbers:
        write_outputs(None, info)
        fail("ParseError", f"model reply contained no integer (finish_reason={choice.get('finish_reason')})")
    return numbers[-1], info


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("problem_statement_path")
    parser.add_argument("--task-id", default="")
    parser.add_argument("--model", default="")
    parser.add_argument("--mode", default="echo", choices=["echo", "llm"])
    parser.add_argument("--base-url", default="")
    parser.add_argument("--out-dir", default=str(OUT_DIR))
    args = parser.parse_args()
    RUN.update(task_id=args.task_id, mode=args.mode, model=args.model, out_dir=args.out_dir)

    problem = Path(args.problem_statement_path).read_text()
    if args.mode == "echo":
        answer, info = solve_echo(problem)
    else:
        answer, info = solve_llm(problem, args.model, args.base_url)

    write_outputs(answer, info)


if __name__ == "__main__":
    main()
