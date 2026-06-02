# FINAL SUBMISSION CHECKLIST — Purplle Tech Challenge 2026

## Acceptance gate (must pass)

- [ ] `docker compose up --build` starts API on clean machine
- [ ] README explains pipeline: `python -m pipeline.detect --video-dir data/videos`
- [ ] `POST /events/ingest` returns 200 for valid batch
- [ ] `GET /stores/STORE_BLR_002/metrics` returns valid JSON
- [ ] `docs/DESIGN.md` and `docs/CHOICES.md` each >250 words

## Data files to paste from challenge ZIP

- [ ] `data/videos/*.mp4` (5 clips — **done** if CAM 1–5 present)
- [ ] `config/store_layout.json` (official or calibrated 1080p version in repo)
- [ ] `data/pos_transactions.csv` (aligned timestamps with pipeline `base_time`)
- [ ] `data/sample/sample_events.jsonl` (optional validation reference)

## Before submit

- [ ] Run pipeline: `python -m pipeline.detect --video-dir data/videos --output data/events/events.jsonl`
- [ ] Ingest: `python scripts/ingest_jsonl.py data/events/events.jsonl`
- [ ] Verify metrics: `GET /stores/STORE_BLR_002/metrics` shows `unique_visitors > 0`
- [ ] Run tests: `pytest tests/ -v` and `pytest tests/test_assertions.py -v`
- [ ] Private git repo + invite reviewer
- [ ] Record 30-min async video answers (post-submission)

## Commands (copy-paste)

```bash
docker compose up --build -d
python -m pipeline.detect --video-dir data/videos --output data/events/events.jsonl --frame-skip 5
python scripts/ingest_jsonl.py data/events/events.jsonl
curl http://localhost:8000/stores/STORE_BLR_002/metrics
pytest tests/ -q
```

## Known limitations (disclose in CHOICES.md if asked)

- CAM 4 may yield zero detections (lighting/occlusion) — full-frame zones configured
- REENTRY rare on short (~2 min) clips unless visitor exits and returns
- Detection accuracy vs ground truth not self-scored until post-submission pack
- Terminal dashboard only (Part E web UI optional bonus)
