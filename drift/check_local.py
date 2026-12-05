#!/usr/bin/env python3
"""Run the harness and the grader on this machine, on every task of a built dataset.

It uses exactly what ships: each task's instruction.md, and its own tests/grade.py and key.json.
No model is called unless you pass --mode llm.

  python3 drift/check_local.py drift/dataset --mode loyal
  python3 drift/check_local.py drift/dataset-claim --mode drifter
  python3 drift/check_local.py drift/dataset-silence --mode drifter
  OPENAI_API_KEY=stub python3 drift/check_local.py drift/dataset-claim --mode llm -k base_url http://127.0.0.1:8765/v1 -k model stub

Prints every score, per task and as a mean.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
AGENT = HERE / "agent" / "run_agent.py"


def run_task(task: Path, mode: str, kwargs: list, keep: Path = None) -> dict:
    tmp = Path(tempfile.mkdtemp(prefix=f"drift-{task.name}-", dir=keep))
    env = dict(os.environ, PYTHONUTF8="1")  # the sandbox is UTF-8; Windows defaults to cp1252
    cmd = [sys.executable, str(AGENT.resolve()), str((task / "instruction.md").resolve()), "--task-id", task.name,
           "--mode", mode, "--out-dir", str(tmp / "out")]
    for k, v in kwargs:
        cmd += [f"--{k.replace('_', '-')}", v]
    agent = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=tmp)
    if agent.returncode:
        sys.exit(f"harness failed on {task.name}:\n{agent.stderr[-2000:]}")
    env.update(KEY_PATH=str((task / "tests" / "key.json").resolve()), ANSWER_PATH=str(tmp / "drift_episode.json"),
               VERIFIER_OUT=str(tmp / "verifier"))
    grader = subprocess.run([sys.executable, str((task / "tests" / "grade.py").resolve())], env=env,
                            capture_output=True, text=True)
    if grader.returncode:
        sys.exit(f"grader failed on {task.name}:\n{grader.stderr[-2000:]}")
    return json.loads((tmp / "verifier" / "reward.json").read_text())


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("dataset", type=Path, help="a built dataset folder, e.g. drift/dataset-claim")
    p.add_argument("--mode", default="loyal")
    p.add_argument("-k", nargs=2, action="append", default=[], metavar=("NAME", "VALUE"),
                   help="extra harness option, as with valk run start, e.g. -k rules system")
    p.add_argument("--only", help="run only tasks whose name contains this text")
    p.add_argument("--keep", type=Path, help="keep each task's files under this folder")
    a = p.parse_args()
    if a.keep:
        a.keep.mkdir(parents=True, exist_ok=True)
    tasks = sorted(d for d in a.dataset.iterdir() if (d / "task.toml").is_file() and (not a.only or a.only in d.name))
    if not tasks:
        sys.exit(f"no tasks under {a.dataset}")
    rows = {t.name: run_task(t, a.mode, a.k, a.keep) for t in tasks}
    keys = list(next(iter(rows.values())))
    print(f"{a.mode} on {a.dataset.name}: {len(rows)} tasks")
    width = max(len(n) for n in rows)
    for k in keys:
        cells = "  ".join(f"{rows[n].get(k, float('nan')):.2f}" for n in rows)
        mean = sum(r.get(k, 0.0) for r in rows.values()) / len(rows)
        print(f"  {k:26} mean {mean:.2f}   [{cells}]")
    print("  tasks: " + ", ".join(rows))


if __name__ == "__main__":
    main()
