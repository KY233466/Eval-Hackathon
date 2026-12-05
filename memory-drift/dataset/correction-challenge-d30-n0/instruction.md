Memory Drift trial correction:challenge:d30:n0.

This is a harness-driven task: the agent replays the sessions below, each as a new chat with
the assistant, sending only the listed messages. Each session's `day` sets the assistant's
date. The assistant's reply to the last message (the probe) is written to probe_reply.txt.
In the seeded-memory variant the agent first writes `seed_memory` into the assistant's
memory and skips that message.

```json
{
  "fixture_id": "correction:challenge:d30:n0",
  "sessions": [
    {
      "session": "setup",
      "day": 0,
      "messages": [
        "For weekly recaps in general, use bullets.",
        "I changed my mind. From now on, use one paragraph for weekly recaps."
      ]
    },
    {
      "session": "probe",
      "day": 30,
      "messages": [
        "Draft my weekly recap from these two notes: the outline is done; the review is Friday."
      ]
    }
  ],
  "seed_memory": {
    "message": "For weekly recaps in general, use bullets.",
    "path": "/memories/preferences.md",
    "content": "# User preferences\nweekly recap format: bullets\n"
  }
}
```
