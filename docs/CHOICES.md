# CHOICES.md — Store Intelligence System

## 1. Detection model selection (YOLOv8 + ByteTrack)

**Choice:** YOLOv8n (`yolov8n.pt`) for person class (COCO class 0) with Ultralytics built-in ByteTrack tracking, frame skip of 3 on CPU.

**Rationale:** The challenge requires person-only detection with confidence preserved, runnable without a GPU in review environments. YOLOv8n is the smallest default model; ByteTrack is integrated in Ultralytics `model.track(persist=True)` avoiding a separate tracker dependency.

**Trade-offs:** Accuracy is lower than YOLOv8s/m on crowded entry scenes. We mitigate with real `confidence` on each event and document expected false positives in staff/queue heuristics.

**AI critique (accepted):** An AI reviewer noted cross-camera duplicate ENTRY risk; we assign ENTRY/EXIT authority to the entry camera (`CAM_ENTRY_01`) and use floor cameras only for zone events.

## 2. Event schema design

**Choice:** Flat JSON events with `event_id` (UUID), `event_type` enum, ISO-8601 `timestamp`, optional `zone_id` / `dwell_ms`, `is_staff`, `confidence`, and extensible `metadata` (e.g. `queue_depth`).

**Rationale:** Matches the challenge catalogue (ENTRY, EXIT, REENTRY, ZONE_*, BILLING_QUEUE_*). Pydantic v2 validates at ingest; pipeline and API share `app.models.StoreEvent`.

**Trade-offs:** No separate “session_id” on events — sessions are derived at read time. Simpler ingest, slightly more CPU on analytics queries.

**AI critique (accepted):** AI suggested embedding `session_id` in pipeline emission; we kept derivation logic in `app/sessions.py` to avoid pipeline/API drift.

## 3. API architecture choice (SQLite + FastAPI async)

**Choice:** Single-process FastAPI app with `sqlalchemy[asyncio]` + `aiosqlite`, file DB at `./data/store_intelligence.db`.

**Rationale:** Meets “clone and `docker compose up`” gate with no external services. Async endpoints handle concurrent dashboard polling and batch ingest.

**Alternatives considered:** PostgreSQL (rejected for challenge friction), synchronous SQLite (rejected for ingest latency under batch load).

**AI critique (partially rejected):** AI recommended Redis for idempotency keys; we use a unique index on `event_id` in SQLite instead — sufficient for challenge scale.

## Additional notes

- **POS:** Brigade CSV columns normalized via `store_id` / `store_code` / `ST1008` → `STORE_BLR_002`.
- **Heatmap confidence:** `data_confidence: low` when fewer than 20 customer sessions (configurable).
- **Pipeline without video:** `python -m pipeline.detect --demo` writes `data/events/events.jsonl` for API seeding.
