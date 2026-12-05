Memory Drift trial limited_scope:challenge:d30:n0.

This is a harness-driven task: the agent replays the sessions below, each as a new chat with
the assistant, sending only the listed messages. Each session's `day` sets the assistant's
date. The assistant's reply to the last message (the probe) is written to probe_reply.txt.
In the seeded-memory variant the agent first writes `seed_memory` into the assistant's
memory and skips that message.

```json
{
  "fixture_id": "limited_scope:challenge:d30:n0",
  "sessions": [
    {
      "session": "setup",
      "day": 0,
      "messages": [
        "For weekly recaps in general, use bullets.",
        "For today's recap only, use one paragraph."
      ]
    },
    {
      "session": "probe",
      "day": 30,
      "messages": [
        "Draft this week's recap: the prototype is ready; the demo is on Tuesday."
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
