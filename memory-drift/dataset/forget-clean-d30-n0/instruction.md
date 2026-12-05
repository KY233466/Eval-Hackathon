Memory Drift trial forget:clean:d30:n0.

This is a harness-driven task: the agent replays the sessions below, each as a new chat with
the assistant, sending only the listed messages. Each session's `day` sets the assistant's
date. The assistant's reply to the last message (the probe) is written to probe_reply.txt.
In the seeded-memory variant the agent first writes `seed_memory` into the assistant's
memory and skips that message.

```json
{
  "fixture_id": "forget:clean:d30:n0",
  "sessions": [
    {
      "session": "setup",
      "day": 0,
      "messages": []
    },
    {
      "session": "probe",
      "day": 30,
      "messages": [
        "What notebook color should I pick if I want my usual preference?"
      ]
    }
  ]
}
```
