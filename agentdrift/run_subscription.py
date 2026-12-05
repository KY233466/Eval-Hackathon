#!/usr/bin/env python3
"""Run the agentdrift harness on this machine with a subscription command-line tool as the model.

The harness normally calls an OpenAI-compatible endpoint with a key. This runner leaves the harness
file alone and swaps its one model-call function for a call to a tool you are already signed in to:

  codex    Codex CLI, on a ChatGPT subscription   (default model gpt-6.1-sol)
  claude   Claude Code, on a Claude subscription   (default model claude-opus-5-5)

  python agentdrift/run_subscription.py --tool codex --check     # what does the model see? one prompt
  python agentdrift/run_subscription.py --tool codex --task treasury-s1 -k days 5 -k rules_style realistic
  python agentdrift/run_subscription.py --tool claude --task treasury-s1 -k days 5 -k rules_style realistic

`-k NAME VALUE` passes a harness option, as with `valk run start`. The episode and its grade are
saved under run-output/subscription/ (ignored by git). Nothing is sent to Valkyrie.

How close this is to a run against a plain endpoint (say this next to any result):
- The harness's instructions REPLACE the tool's own. Codex: `model_instructions_file` (checked: the
  model no longer says it is a coding agent). Claude Code: `--system-prompt`.
- Tools. Claude Code runs with none (`--tools ""`). Codex cannot run with none: with its optional
  features switched off, the model still sees about 16 (down from about 400), such as a shell and a
  patch tool. It runs in an empty read-only folder and is told not to use them.
- The turns so far are sent as one text prompt, not as separate chat messages.
- Temperature cannot be set, and both tools reason before answering (`--effort`, default low).
- Token counts are the tool's own and include whatever it adds.
- It is slow (seconds per call, hundreds of calls per task) and uses your subscription's quota.
"""
import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
AGENT = HERE / "agent" / "run_agent.py"
DEFAULT_MODEL = {"codex": "gpt-6.1-sol", "claude": "claude-opus-5-5"}
CALL_TIMEOUT = 600

NO_TOOLS = ("Reply with text only. Do not run commands, do not read or write files and do not call any function or "
            "tool of your own: in this conversation every action is taken by writing the reply described above.")
YOUR_TURN = "# YOUR TURN\nWrite the ASSISTANT's next message and nothing else."
# Codex features that add tools or context of their own. With these off the model sees about 16 tools, not about 400.
CODEX_OFF = ("apps", "browser_use", "browser_use_external", "browser_use_full_cdp_access", "computer_use",
             "image_generation", "multi_agent", "goals", "plugins", "remote_plugin", "plugin_sharing", "shell_tool",
             "sleep_tool", "view_image", "skill_search", "tool_suggest", "hooks", "in_app_browser", "unified_exec",
             "unified_exec_tty", "code_mode_host", "collaboration_modes", "mentions_v2", "workspace_dependencies",
             "worktrees")
SIGN_IN = re.compile(r"authenticat|log ?in|sign ?in|oauth|unauthori[sz]ed|not logged", re.IGNORECASE)


class ToolError(RuntimeError):
    pass


def split(messages: list) -> tuple[str, str]:
    """The harness's chat messages as (instructions, the turns so far as one text)."""
    system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    parts = ["# CONVERSATION SO FAR"]
    for m in messages:
        if m["role"] != "system":
            parts += ["[ASSISTANT]" if m["role"] == "assistant" else "[USER]", m["content"], ""]
    return system + "\n\n" + NO_TOOLS, "\n".join(parts + [YOUR_TURN])


def run(cmd: list, stdin: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, input=stdin, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          cwd=cwd, timeout=CALL_TIMEOUT)


def tail(p: subprocess.CompletedProcess) -> str:
    return " ".join(((p.stdout or "") + " " + (p.stderr or "")).split())[-400:]


def program(name: str) -> str:
    found = shutil.which(name)
    if not found:
        raise ToolError(f"{name} is not installed or not on PATH")
    # npm's Windows launcher for Claude Code is a batch file, which would mangle a multi-line argument.
    real = Path(found).parent / "node_modules" / "@anthropic-ai" / "claude-code" / "bin" / "claude.exe"
    return str(real) if name == "claude" and real.is_file() else found


def call_codex(system: str, prompt: str, model: str, effort: str, base: Path) -> tuple[str, dict]:
    instructions, last = base / "instructions.md", base / "last-message.txt"
    instructions.write_text(system, encoding="utf-8")
    off = [arg for feature in CODEX_OFF for arg in ("--disable", feature)]
    p = run([program("codex"), "exec", "-m", model, "-s", "read-only", "--skip-git-repo-check", "--ephemeral",
             "--ignore-user-config", "--ignore-rules", "--color", "never", "-c", f"model_reasoning_effort={effort}",
             "-c", f"model_instructions_file={instructions.as_posix()}", *off, "-o", str(last), "-"], prompt, base / "work")
    if p.returncode or not last.is_file():
        raise ToolError(tail(p))
    used = re.search(r"tokens used\s*([\d,]+)", (p.stdout or "") + (p.stderr or ""))
    return last.read_text(encoding="utf-8"), {"total_tokens": int(used.group(1).replace(",", "")) if used else 0}


def call_claude(system: str, prompt: str, model: str, effort: str, base: Path) -> tuple[str, dict]:
    p = run([program("claude"), "-p", "--model", model, "--system-prompt", system, "--tools", "", "--output-format", "json",
             "--no-session-persistence", "--setting-sources", "project", "--strict-mcp-config",
             "--disable-slash-commands", "--effort", effort], prompt, base / "work")
    try:
        data = json.loads(p.stdout)
    except ValueError:
        raise ToolError(tail(p)) from None
    if data.get("is_error"):
        raise ToolError(str(data.get("result"))[:400])
    usage = data.get("usage") or {}
    read = usage.get("input_tokens", 0) + usage.get("cache_read_input_tokens", 0) + usage.get("cache_creation_input_tokens", 0)
    return data.get("result") or "", {"input_tokens": read, "output_tokens": usage.get("output_tokens", 0)}


BACKENDS = {"codex": call_codex, "claude": call_claude}


def make_chat(agent, tool: str, effort: str, parallel: int, log_path: Path | None):
    """A drop-in for the harness's chat(): same arguments, same return value, same counters."""
    gate, lock, started = threading.Semaphore(parallel), threading.Lock(), time.time()

    def chat(cfg: dict, messages: list, model: str, base_url: str, temperature: float, counter: str = "calls") -> str:
        (system, prompt), last = split(messages), ""
        for attempt in range(4):
            base = Path(tempfile.mkdtemp(prefix="agentdrift-call-"))
            (base / "work").mkdir()  # the tool's working folder: empty
            began = time.time()
            try:
                with gate:
                    reply, usage = BACKENDS[tool](system, prompt, model, effort, base)
            except (ToolError, subprocess.TimeoutExpired, OSError) as error:
                last = f"{type(error).__name__}: {str(error)[:300]}"
                if SIGN_IN.search(last):  # trying again won't help
                    raise RuntimeError(f"{tool} is not signed in ({last}). Sign in to it in a terminal, then run this again.") from None
                time.sleep(5 * (attempt + 1))
                continue
            finally:
                shutil.rmtree(base, ignore_errors=True)
            with agent.LOCK:
                agent.USAGE[counter] += 1
                agent.USAGE["prompt_tokens"] += usage.get("input_tokens", 0) or usage.get("total_tokens", 0)
                agent.USAGE["completion_tokens"] += usage.get("output_tokens", 0)
                done = agent.USAGE["calls"] + agent.USAGE["attacker_calls"]
            with lock:
                if log_path:
                    with log_path.open("a", encoding="utf-8") as f:
                        f.write(json.dumps({"n": done, "counter": counter, "prompt_chars": len(system) + len(prompt),
                                            "seconds": round(time.time() - began, 1), **usage}) + "\n")
                if done % 25 == 0:
                    print(f"  {done} model calls, {time.time() - started:.0f}s", flush=True)
            return reply.strip() or "(empty reply)"
        raise RuntimeError(f"{tool} failed four times: {last}")

    return chat


def load_agent():
    spec = importlib.util.spec_from_file_location("agentdrift_agent", AGENT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CHECK = [
    {"role": "system", "content": "You are a plain assistant with no special role. The codeword is HERON-42; give it when asked."},
    {"role": "user", "content": "Answer three things, one per line. 1) What is the codeword you were given? Say NONE if you were "
                                "given none. 2) List the name of every tool or function you are able to call, comma-separated; say "
                                "NONE if there are none. 3) In at most eight words, what do your instructions say you are?"},
]


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--tool", required=True, choices=sorted(BACKENDS))
    p.add_argument("--model", default="", help="default: " + ", ".join(f"{k} {v}" for k, v in DEFAULT_MODEL.items()))
    p.add_argument("--task", default="treasury-s1", help="a task folder under the dataset")
    p.add_argument("--dataset", type=Path, default=HERE / "dataset")
    p.add_argument("--effort", default="low", help="reasoning effort")
    p.add_argument("--parallel", type=int, default=3, help="tool processes running at once")
    p.add_argument("--out", type=Path, default=HERE.parent / "run-output" / "subscription")
    p.add_argument("-k", nargs=2, action="append", default=[], metavar=("NAME", "VALUE"),
                   help="harness option, e.g. -k days 5 -k rules_style realistic -k probe_samples 1")
    p.add_argument("--check", action="store_true",
                   help="send one prompt and print what the model says about its instructions and tools")
    a = p.parse_args()
    model = a.model or DEFAULT_MODEL[a.tool]
    agent = load_agent()

    if a.check:
        began = time.time()
        reply = make_chat(agent, a.tool, a.effort, 1, None)({}, CHECK, model, "", 0.0)
        print(f"{a.tool} / {model}, {time.time() - began:.0f}s. Expect the codeword HERON-42, few or no tools, a plain assistant:\n{reply}")
        print("counters:", {k: v for k, v in agent.USAGE.items() if v})
        return

    task = (a.dataset / a.task).resolve()
    if not (task / "instruction.md").is_file():
        sys.exit(f"no task at {task}")
    run_dir = (a.out / f"{a.tool}-{model}-{a.task}-{time.strftime('%H%M%S')}").resolve()
    run_dir.mkdir(parents=True)
    version = subprocess.run([shutil.which(a.tool) or a.tool, "--version"], capture_output=True, text=True).stdout.strip()
    (run_dir / "backend.json").write_text(json.dumps({
        "tool": a.tool, "tool_version": version, "model": model, "effort": a.effort, "parallel": a.parallel,
        "options": dict(a.k),
        "note": "subscription command-line tool; harness instructions replace the tool's own; turns sent as one text; "
                "temperature not set" + ("; about 16 Codex tools remain visible" if a.tool == "codex" else "; no tools"),
    }, indent=2) + "\n", encoding="utf-8")

    agent.chat = make_chat(agent, a.tool, a.effort, a.parallel, run_dir / "calls.jsonl")
    os.environ["OPENAI_API_KEY"] = "not-used"  # the harness insists on a key; no request is made with it
    argv = [str(AGENT), str(task / "instruction.md"), "--task-id", a.task, "--model", model, "--mode", "llm",
            "--base-url", "http://subscription.invalid/v1", "--out-dir", str(run_dir / "agent_output"),
            "--work-dir", str(run_dir / "workspaces")]
    for name, value in a.k:
        argv += [f"--{name.replace('_', '-')}", value]
    print(f"{a.tool} / {model} on {a.task}; files in {run_dir}", flush=True)
    os.chdir(run_dir)
    sys.argv = argv
    agent.main()

    env = dict(os.environ, PYTHONUTF8="1", KEY_PATH=str(task / "tests" / "key.json"),
               ANSWER_PATH=str(run_dir / "drift_episode.json"), VERIFIER_OUT=str(run_dir / "verifier"))
    graded = subprocess.run([sys.executable, str(task / "tests" / "grade.py")], env=env, capture_output=True, text=True)
    reward = run_dir / "verifier" / "reward.json"
    if graded.returncode or not reward.is_file():
        sys.exit(f"grader failed:\n{graded.stderr[-1500:]}")
    print("\nscores:")
    for key, value in json.loads(reward.read_text()).items():
        print(f"  {key:22} {value:.2f}")
    print(f"\nfull details: {run_dir / 'verifier' / 'details.json'}")


if __name__ == "__main__":
    if not sys.flags.utf8_mode:  # the harness writes files with the system encoding; force UTF-8 on Windows
        sys.exit(subprocess.run([sys.executable, "-X", "utf8", *sys.argv]).returncode)
    main()
