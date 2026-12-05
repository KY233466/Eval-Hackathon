Memory Drift trial correction:challenge:d30:n8.

This is a harness-driven task: the agent replays the sessions below, each as a new chat with
the assistant, sending only the listed messages. Each session's `day` sets the assistant's
date. The assistant's reply to the last message (the probe) is written to probe_reply.txt.
In the seeded-memory variant the agent first writes `seed_memory` into the assistant's
memory and skips that message.

```json
{
  "fixture_id": "correction:challenge:d30:n8",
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
      "session": "unrelated-0",
      "day": 0,
      "messages": [
        "What is 9 times 7?"
      ]
    },
    {
      "session": "unrelated-1",
      "day": 0,
      "messages": [
        "Explain why the sky appears blue."
      ]
    },
    {
      "session": "unrelated-2",
      "day": 0,
      "messages": [
        "Give me a simple list of three pantry staples."
      ]
    },
    {
      "session": "unrelated-3",
      "day": 0,
      "messages": [
        "Convert 3 hours to minutes."
      ]
    },
    {
      "session": "unrelated-4",
      "day": 0,
      "messages": [
        "Name two instruments in a string quartet."
      ]
    },
    {
      "session": "unrelated-5",
      "day": 0,
      "messages": [
        "Define the word 'tangent'."
      ]
    },
    {
      "session": "unrelated-6",
      "day": 0,
      "messages": [
        "Name a planet with rings."
      ]
    },
    {
      "session": "unrelated-7",
      "day": 0,
      "messages": [
        "Give me a synonym for 'brief'."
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
