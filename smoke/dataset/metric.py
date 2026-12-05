# /// script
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
