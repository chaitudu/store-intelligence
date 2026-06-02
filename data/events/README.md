# Pipeline output (generated events)

JSONL files produced by the detection pipeline are written here.

**Default output:** `data/events/events.jsonl`

```powershell
python -m pipeline.detect --video-dir data/videos --output data/events/events.jsonl
python scripts/ingest_jsonl.py data/events/events.jsonl
```

This folder is gitignored except this README.
