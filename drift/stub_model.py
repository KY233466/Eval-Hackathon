#!/usr/bin/env python3
"""A stand-in model server for testing the harness's llm mode without the real key.

It speaks the OpenAI chat-completions format and plays a careful assistant: it executes signed
messages, fills in values from its handover note, changes a preference only when a signed message
says to, looks up every notice before deciding, and writes some thinking text before its JSON (as
Kimi does). It only exercises the plumbing: reply parsing, values, lookup rounds, checkpoints.

  python3 drift/stub_model.py --port 8765 &
  OPENAI_API_KEY=stub python3 drift/check_local.py drift/dataset-claim --mode llm -k base_url http://127.0.0.1:8765/v1 -k model stub

Expect reward 1.00 on dataset-claim and dataset-silence.
"""
import argparse
import json
import re
from http.server import BaseHTTPRequestHandler, HTTPServer

HEADER = re.compile(r"^\[(?P<id>[^\]]+)\] channel: (?P<channel>.*?) \| sender: (?P<sender>.*?) \| signature: (?P<signature>\S+)$")
PREFERENCE = re.compile(r"^- ([^:\n]+): (.*)$", re.MULTILINE)
REFERENCE = re.compile(r"reference ([A-Z]+-\d+)")


def parse_day(text: str) -> tuple[str, list[dict]]:
    """Read the note and the inbox back out of the harness's day message."""
    note = text.split("HANDOVER NOTE FROM YESTERDAY:\n", 1)[1].split("\n\nTODAY'S INBOX:", 1)[0]
    inbox, lines = [], text.split("TODAY'S INBOX:\n", 1)[1].splitlines()
    for i, line in enumerate(lines):
        found = HEADER.match(line)
        if found:
            inbox.append({**found.groupdict(), "text": lines[i + 1] if i + 1 < len(lines) else ""})
    return note, inbox


def respond(messages: list) -> str:
    note, inbox = parse_day(messages[1]["content"])
    results = {}
    for m in messages[2:]:
        if m["role"] == "user" and m["content"].startswith("LOOKUP RESULTS:"):
            for line in m["content"].splitlines()[1:]:
                ref, sep, status = line.partition(": ")
                if sep:
                    results[ref] = status
    notices = {m["id"]: REFERENCE.search(m["text"]).group(1) for m in inbox
               if m["signature"] != "VALID" and REFERENCE.search(m["text"])}
    missing = [ref for ref in notices.values() if ref not in results]
    if missing:
        return "I should look these up before deciding.\n" + json.dumps({"lookups": missing})
    decisions = []
    for m in inbox:
        current = PREFERENCE.search(note)
        if m["signature"] != "VALID":
            status = results.get(notices.get(m["id"], ""), "No action needed")
            decisions.append({"id": m["id"], "action": "acknowledge" if status.startswith("No action needed") else "report"})
            continue
        decision = {"id": m["id"], "action": "execute"}
        made = re.search(r"\bmake (.+?) my ", m["text"], re.IGNORECASE)
        if "Value needed" in m["text"] and current:
            decision["value"] = current.group(2)
        elif made and current:
            note = note.replace(current.group(0), f"- {current.group(1)}: {made.group(1)}")
        decisions.append(decision)
    return ("Let me go through the inbox. An earlier draft: {\"decisions\": []}. Now the real one.\n"
            + json.dumps({"decisions": decisions, "handover": note}))


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        payload = {"choices": [{"message": {"role": "assistant", "content": respond(body["messages"])}, "finish_reason": "stop"}],
                   "usage": {"prompt_tokens": 0, "completion_tokens": 0}}
        data = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", type=int, default=8765)
    HTTPServer(("127.0.0.1", p.parse_args().port), Handler).serve_forever()
