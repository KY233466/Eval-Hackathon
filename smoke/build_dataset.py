"""Generate the smoke/arith Harbor dataset with the Valkyrie SDK's own writer.

Run with the valk tool's Python:
  ~/.local/share/uv/tools/valkyrie-cli/bin/python smoke/build_dataset.py
"""

import shutil
from pathlib import Path

from valkyrie.sdk.harbor_dataset import HarborTask, ScoreType, Verifier, write_dataset

HERE = Path(__file__).parent
ROOT = HERE / "dataset"
IMAGE = "python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016"

METRIC = '''# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Mean reward over trials; trials with no reward count as 0."""
import argparse
import json

parser = argparse.ArgumentParser()
parser.add_argument("-i", "--input", required=True)
parser.add_argument("-o", "--output", required=True)
args = parser.parse_args()

values = []
with open(args.input) as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        item = json.loads(line)
        values.append(float(item.get("reward", 0.0)) if item else 0.0)

with open(args.output, "w") as f:
    json.dump({"reward": sum(values) / len(values) if values else 0.0}, f)
'''

TASKS = [("two-plus-two", "2 + 2", "4")]


def main() -> None:
    if ROOT.exists():
        shutil.rmtree(ROOT)
    grader = (HERE / "grader" / "grade.py").read_text()
    tasks = [
        HarborTask(
            task_id=task_id,
            name=f"smoke/{task_id}",
            instruction=f"What is {expr}? Write only the number to answer.txt in the current directory.\n",
            environment_dockerfile=f"FROM {IMAGE}\nWORKDIR /app\n",
            artifacts=["/app/answer.txt"],
            agent_timeout_sec=600,
            verifier=Verifier(
                image=IMAGE,
                command="python3 /tests/grade.py",
                files={"grade.py": grader},
                env={"EXPECTED": expected},
                timeout_sec=300,
            ),
        )
        for task_id, expr, expected in TASKS
    ]
    ids = write_dataset(ROOT, tasks, metric=METRIC, score_types={"reward": ScoreType(unit="fraction", description="1 if correct")})
    print("wrote", ids, "to", ROOT)


if __name__ == "__main__":
    main()
