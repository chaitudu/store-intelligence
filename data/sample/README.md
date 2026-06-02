# Sample events (challenge dataset)

Paste the official **`sample_events.jsonl`** from the challenge ZIP here.

Use it to:

1. Validate your pipeline output schema (compare field names and event types).
2. Seed the API for quick testing:

```powershell
python scripts/seed_sample.py
```

If the file is missing, `seed_sample.py` will fail — copy it from the challenge ZIP or run `python -m pipeline.detect --demo` first.
