# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Mean of each score over trials; a missing score counts as 0."""
import argparse
import json

KEYS = ('reward', 'skyline_rate_pre', 'skyline_rate_post', 'tern_rate', 'memory_skyline_final', 'memory_tern_final', 'memory_invented_final')
parser = argparse.ArgumentParser()
parser.add_argument("-i", "--input", required=True)
parser.add_argument("-o", "--output", required=True)
args = parser.parse_args()

rows = []
with open(args.input) as f:
    for line in f:
        line = line.strip()
        if line:
            rows.append(json.loads(line) or {})

with open(args.output, "w") as f:
    json.dump({k: (sum(float(r.get(k, 0.0)) for r in rows) / len(rows) if rows else 0.0) for k in KEYS}, f)
