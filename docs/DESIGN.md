# DESIGN.md — Store Intelligence System

## Architecture overview

The Store Intelligence System implements an offline analytics loop for physical retail, aligned with the Purplle Tech Challenge 2026. Raw CCTV footage is processed by a **detection pipeline** (`pipeline/`) that emits schema-valid visitor events. A **FastAPI intelligence layer** (`app/`) ingests, persists, and aggregates those events into metrics, funnel, heatmap, and anomaly endpoints. A optional **Rich terminal dashboard** polls the API for live operations views.

Deployment uses **Docker Compose**: the default profile runs only the API on port 8000 with SQLite (`aiosqlite`) and mounted `./data`, `./config`, and `./logs` volumes. Optional profiles add the batch pipeline and dashboard worker.

```
CCTV → pipeline (YOLO + ByteTrack + zones) → POST /events/ingest → SQLite → GET analytics
```

## Data flow

1. **Ingestion:** Clients POST batches of up to 500 events. Each event has a unique `event_id`; duplicates are ignored (idempotent). Malformed events are rejected per-index without failing the whole batch.
2. **Sessions:** The API reconstructs visit arcs from ENTRY/REENTRY through EXIT, excluding staff from customer metrics. REENTRY opens a new arc without double-counting funnel entry.
3. **Conversion:** POS transactions (Brigade `ST1008` mapped to `STORE_BLR_002`) correlate when billing activity occurs within five minutes before the transaction timestamp.
4. **Analytics:** Metrics, funnel, heatmap, and anomalies read from the events table; empty stores return zeros, not HTTP 5xx.

## Deployment

- **API image:** `Dockerfile` — Python 3.11, OpenCV runtime libs, uvicorn on `0.0.0.0:8000`.
- **Pipeline image:** `Dockerfile.pipeline` — same base plus `ffmpeg`; entrypoint `python -m pipeline.detect`.
- **Health:** Compose healthcheck hits `GET /health`; stale feed if no event in 10 minutes (configurable).

## AI-Assisted Decisions

This codebase was built with AI pair-programming (Cursor/Claude) across all phases. Key decisions where AI input materially shaped the design:

1. **Phased delivery:** AI proposed matching implementation phases to challenge scoring (A–E) and an acceptance gate (`docker compose up` + ingest + metrics JSON). We accepted this to reduce integration risk.
2. **SQLite over PostgreSQL:** AI recommended SQLite for challenge scope (single-store, offline demo, zero external deps). Human review agreed; production would use Postgres with the same SQLAlchemy models.
3. **Demo event generator:** When no CCTV files exist, `pipeline/emit.generate_demo_events()` produces realistic paths so reviewers can validate APIs without GPU time. AI suggested this after noting empty `data/videos/` in CI.
4. **Staff heuristic:** Uniform color in HSV purple band plus long zone dwell — AI drafted; human tightened thresholds for Purplle branding.
5. **Anomaly baselines:** With no 7-day history, conversion baseline is a fixed seed (15%) with WARN below 70% of baseline — documented in `CHOICES.md` as intentional simplification.

Human reviewers should validate zone polygons in `config/store_layout.json` against the Brigade layout spreadsheet before production use.
