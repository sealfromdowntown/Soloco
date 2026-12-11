# Evals

Every failed run you save as a test becomes a JSON file in `cases/`. CI replays them
with recorded model responses (no API cost) and checks the assertions.

Case format (`cases/<name>.json`):

```json
{
  "name": "example-write-file",
  "task": "write hi into a.txt",
  "recorded_responses": [ {"role": "assistant", "content": "done"} ],
  "assertions": [ {"type": "final_message_contains", "text": "done"} ]
}
```

Phase 2 job: the "Save as test" button in the UI writes this file from a failed run.
Live evals (real model calls, 3 repeats) go in a separate folder and run on a schedule.
