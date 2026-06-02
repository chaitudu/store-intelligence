# Data setup — Purplle Tech Challenge 2026

Copy files from the **challenge ZIP** into this repository as follows.

## Folder map

| Challenge ZIP file | Paste here |
|------------------|------------|
| All CCTV clips (`*.mp4`) | `data/videos/` |
| `store_layout.json` | `config/store_layout.json` |
| `pos_transactions.csv` | `data/pos_transactions.csv` |
| `sample_events.jsonl` | `data/sample/sample_events.jsonl` |
| `assertions.py` | Merge into `tests/test_assertions.py` (10 template tests included) |

## After copying

```powershell
cd store-intelligence
docker compose up --build -d

# Process your clips (CPU: slow; GPU recommended)
python -m pipeline.detect --video-dir data/videos --output data/events/events.jsonl

# Load events into API
python scripts/ingest_jsonl.py data/events/events.jsonl

# Verify
Invoke-RestMethod http://localhost:8000/stores/STORE_BLR_002/metrics
pytest tests/ -v
pytest tests/test_assertions.py -v
```

## POS CSV format (official)

```csv
store_id,transaction_id,timestamp,basket_value_inr
STORE_BLR_002,TXN_00441,2026-03-03T14:38:12Z,1240.00
```

## Licence

Do **not** commit video files or redistribute challenge footage. They stay in `data/videos/` (gitignored).
