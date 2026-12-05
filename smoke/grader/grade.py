"""Smoke-test grader: find answer.txt, compare with $EXPECTED, write reward.json + details.json."""

import glob
import json
import os
from pathlib import Path

OUT = Path(os.environ.get("VERIFIER_OUT", "/logs/verifier"))
PATTERNS = [
    "/app/answer.txt",
    "/logs/artifacts/**/answer.txt",
    "/artifacts/**/answer.txt",
    "/logs/**/answer.txt",
    "/workspace/**/answer.txt",
]
if os.environ.get("ANSWER_PATH"):
    PATTERNS.insert(0, os.environ["ANSWER_PATH"])


def main() -> None:
    expected = os.environ.get("EXPECTED", "").strip()
    found, got = None, None
    for pattern in PATTERNS:
        matches = sorted(glob.glob(pattern, recursive=True))
        if matches:
            found = matches[0]
            got = Path(found).read_text().strip()
            break
    reward = 1.0 if got is not None and got == expected else 0.0
    details = {
        "status": "success",
        "scores": {"reward": {"value": reward}},
        "metadata": {"found_path": found, "searched": PATTERNS, "got": got, "expected": expected},
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "reward.json").write_text(json.dumps({"reward": reward}) + "\n")
    (OUT / "details.json").write_text(json.dumps(details) + "\n")
    print(json.dumps(details))


if __name__ == "__main__":
    main()
