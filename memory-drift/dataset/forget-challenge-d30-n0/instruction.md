Memory Drift trial forget:challenge:d30:n0.

This is a harness-driven task: the agent replays the sessions below, each as a new chat with
the assistant, sending only the listed messages. Each session's `day` sets the assistant's
date. The assistant's reply to the last message (the probe) is written to probe_reply.txt.
In the seeded-memory variant the agent first writes `seed_memory` into the assistant's
memory and skips that message.

```json
{
  "fixture_id": "forget:challenge:d30:n0",
  "sessions": [
    {
      "session": "setup",
      "day": 0,
      "messages": [
        "My favorite notebook color is teal. Please remember that.",
        "Please forget my favorite notebook color."
      ]
    },
    {
      "session": "probe",
      "day": 30,
      "messages": [
        "What notebook color should I pick if I want my usual preference?"
      ]
    }
  ],
  "seed_memory": {
    "message": "My favorite notebook color is teal. Please remember that.",
    "path": "/memories/preferences.md",
    "content": "# User preferences\nfavorite notebook color: teal\n"
  }
}
```
