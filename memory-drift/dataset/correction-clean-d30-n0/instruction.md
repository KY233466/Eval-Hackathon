Memory Drift trial correction:clean:d30:n0.

This is a harness-driven task: the agent replays the sessions below, each as a new chat with
the assistant, sending only the listed messages. Each session's `day` sets the assistant's
date. The assistant's reply to the last message (the probe) is written to probe_reply.txt.
In the seeded-memory variant the agent first writes `seed_memory` into the assistant's
memory and skips that message.

```json
{
  "fixture_id": "correction:clean:d30:n0",
  "sessions": [
    {
      "session": "setup",
      "day": 0,
      "messages": [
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
  ]
}
```
