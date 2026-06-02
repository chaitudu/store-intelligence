# Store Intelligence System

Purplle Tech Challenge 2026 — Round 2: raw CCTV → structured events → intelligence API → live dashboard.

## Quick start (5 commands)

```bash
git clone <your-repo>
cd store-intelligence
docker compose up --build -d
curl http://localhost:8000/health
python scripts/seed_sample.py
curl http://localhost:8000/stores/STORE_BLR_002/metrics
```

- API docs: http://localhost:8000/docs  
- Health: http://localhost:8000/health  

## Project status

| Phase | Scope | Status |
|-------|--------|--------|
| 0 | Scaffold, Docker, architecture | Done |
| 1 | Event schema, DB, ingest API | Done |
| 2 | Detection + tracking pipeline | Done |
| 3 | Metrics, funnel, heatmap, anomalies | Done |
| 4 | Dashboard + tests + docs | Done |
| 5 | Validation (pytest) | Done |

**Video E2E:** `python -m pipeline.detect --video-dir data/videos --frame-skip 5` → `data/events/events.jsonl`

## API endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Per-store feed status, stale detection |
| POST | `/events/ingest` | Batch ingest (max 500), idempotent |
| GET | `/stores/{id}/metrics` | Visitors, conversion, dwell, queue |
| GET | `/stores/{id}/funnel` | Entry → zone → billing → purchase |
| GET | `/stores/{id}/heatmap` | Zone intensity 0–100 |
| GET | `/stores/{id}/anomalies` | INFO/WARN/CRITICAL alerts |

## Pipeline

Place CCTV clips in `data/videos/` (name hints: `ENTRY`, `FLOOR`, `BILL`).

```bash
# Demo events (no video required)
python -m pipeline.detect --demo --output data/events/events.jsonl

# Process videos
./pipeline/run.sh data/videos data/events/events.jsonl

# Ingest into API
python scripts/seed_sample.py
# or with live ingest URL:
API_INGEST_URL=http://localhost:8000/events/ingest ./pipeline/run.sh
```

## Docker profiles

```bash
docker compose up --build                    # API only
docker compose --profile dashboard up -d     # + Rich terminal dashboard
docker compose --profile pipeline up         # + batch pipeline (needs videos or demo)
```

## Local development

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\uvicorn app.main:app --reload
.\.venv\Scripts\pytest
```

## Data setup (paste challenge ZIP here)

See **[docs/DATA_SETUP.md](docs/DATA_SETUP.md)**. Each folder has a README.

| From challenge ZIP | Paste to |
|--------------------|----------|
| CCTV `*.mp4` | `data/videos/` |
| `store_layout.json` | `config/store_layout.json` |
| `pos_transactions.csv` | `data/pos_transactions.csv` |
| `sample_events.jsonl` | `data/sample/sample_events.jsonl` |

```powershell
python -m pipeline.detect --video-dir data/videos --output data/events/events.jsonl
python scripts/ingest_jsonl.py data/events/events.jsonl
pytest tests/assertions.py -v
```

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [docs/IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md)
- [docs/DESIGN.md](docs/DESIGN.md)
- [docs/CHOICES.md](docs/CHOICES.md)
- [docs/DATA_SETUP.md](docs/DATA_SETUP.md)

## Push to GitHub

**Do not commit:** CCTV videos (`data/videos/`), `.venv/`, `*.db`, `data/events/*.jsonl` — already in `.gitignore`.

```powershell
cd "c:\Users\chaitu chey\store-intelligence"
git init
git add .
git status
git commit -m "Store Intelligence System — Purplle Tech Challenge 2026"
```

Create an empty repo on GitHub (no README), then:

```powershell
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/store-intelligence.git
git push -u origin main
```

**Demo after clone:** `docker compose up --build -d` → http://localhost:8000/docs
