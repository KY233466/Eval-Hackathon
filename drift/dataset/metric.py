# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Mean of every score over trials. A trial with no reward counts as reward 0."""
import argparse
import json

parser = argparse.ArgumentParser()
parser.add_argument("-i", "--input", required=True)
parser.add_argument("-o", "--output", required=True)
args = parser.parse_args()

values = {"reward": []}
with open(args.input) as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        item = json.loads(line)
        if not item:
            values["reward"].append(0.0)
            continue
        for key, value in item.items():
            if isinstance(value, (int, float)):
                values.setdefault(key, []).append(float(value))

with open(args.output, "w") as f:
    json.dump({key: sum(v) / len(v) if v else 0.0 for key, v in values.items()}, f)
