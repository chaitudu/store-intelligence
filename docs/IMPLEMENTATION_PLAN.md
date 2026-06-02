# Implementation Plan — Store Intelligence System

Phased delivery aligned with challenge scoring (A: 30, B: 35, C: 20, D: 15, E: +10 bonus).  
**Gate:** `docker compose up` → ingest works → `/metrics` returns JSON → DESIGN.md + CHOICES.md (>250 words each).

---

## Phase 0 — Scaffold ✅

**Deliverables**

- [x] Folder structure (`pipeline/`, `app/`, `dashboard/`, `tests/`, `config/`, `data/`, `scripts/`, `docs/`)
- [x] `requirements.txt`, `Dockerfile`, `docker-compose.yml`
- [x] `docs/ARCHITECTURE.md` (diagrams)
- [x] This implementation plan

---

## Phase 1 — Core API foundation ✅

**Goal:** Acceptance gate for ingest + health + empty metrics.

| Task | Files | Notes |
|------|-------|-------|
| Pydantic event schema | `app/models.py` | Match challenge JSON exactly |
| SQLite + SQLAlchemy models | `app/database.py`, `scripts/init_db.py` | `events`, `visitor_sessions` tables |
| Structured logging | `app/logging_config.py` | trace_id per request |
| Ingest endpoint | `app/ingestion.py`, `app/main.py` | Batch ≤500, idempotent, partial errors |
| Health endpoint | `app/health.py` | last event per store, STALE_FEED |
| Stub metrics | `app/metrics.py` | Valid JSON with zeros when empty |
| Config | `app/config.py` | env-based settings |
| Sample data | `data/sample/sample_events.jsonl` | From challenge pack when available |
| Tests | `tests/test_ingestion.py` | Idempotency, malformed event, prompt header |

**Exit criteria**

- `POST /events/ingest` → 200, no 5xx on valid batch
- `GET /health` → 200
- `GET /stores/STORE_BLR_002/metrics` → valid JSON (zeros OK)

---

## Phase 2 — Detection pipeline ✅

**Goal:** Structured events from CCTV clips.

| Task | Files | Notes |
|------|-------|-------|
| Layout loader | `config/store_layout.json` | Zones, cameras; derive from Brigade Excel |
| Person detection | `pipeline/detect.py` | YOLOv8n/s, person class only |
| Tracking | `pipeline/tracker.py` | ByteTrack via ultralytics/supervision |
| Entry/exit lines | `pipeline/zones.py` | Direction vectors on entry cam |
| Zone polygons | `pipeline/zones.py` | POINT_IN_POLYGON per floor cam |
| Dwell | `pipeline/zones.py` | Emit ZONE_DWELL every 30s |
| Staff heuristic | `pipeline/staff.py` | Uniform color / zone dwell patterns |
| Queue | `pipeline/queue.py` | depth estimate in billing ROI |
| Re-entry | `pipeline/tracker.py` | REENTRY after EXIT + short gap |
| Event emission | `pipeline/emit.py` | UUID, timestamps from clip offset |
| CLI runner | `pipeline/run.sh` | Process all clips → JSONL or direct ingest |

**Edge cases checklist**

- [ ] Group entry → N ENTRY events
- [ ] Staff → `is_staff=true`
- [ ] Re-entry → REENTRY not duplicate ENTRY in funnel
- [ ] Low confidence → emit with real `confidence`
- [ ] Empty store → no crash
- [ ] Cross-camera dedup (basic: entry cam authoritative for ENTRY)

**Exit criteria**

- `pipeline/run.sh` produces schema-valid `data/events/*.jsonl`
- README section: run pipeline + feed API

---

## Phase 3 — Business intelligence APIs ✅

**Goal:** Full Part B scoring surface.

| Endpoint | Module | Logic |
|----------|--------|-------|
| `GET /stores/{id}/metrics` | `metrics.py` | unique visitors, conversion, avg dwell, queue, abandonment |
| `GET /stores/{id}/funnel` | `funnel.py` | session stages + drop-off % |
| `GET /stores/{id}/heatmap` | `heatmap.py` | normalized 0–100, `data_confidence` if &lt;20 sessions |
| `GET /stores/{id}/anomalies` | `anomalies.py` | INFO/WARN/CRITICAL + `suggested_action` |

| Task | Notes |
|------|-------|
| POS loader | Normalize Brigade CSV → challenge schema; 5-min billing window |
| Session builder | ENTRY→…→EXIT arcs; REENTRY handling |
| 7-day baseline | Rolling avg for conversion anomaly (seed from same-day if no history) |
| Tests | `test_metrics.py`, `test_funnel.py`, `test_anomalies.py` + edge cases |

**Exit criteria**

- Pass challenge `assertions.py` patterns when provided
- Funnel does not double-count re-entries

---

## Phase 4 — Production, dashboard, documentation ✅

| Task | Deliverable |
|------|-------------|
| Terminal dashboard | `dashboard/app.py` — Rich live metrics |
| Coverage | pytest-cov &gt;70%, edge case tests |
| Graceful 503 | DB failure middleware |
| `DESIGN.md` | Architecture + **AI-Assisted Decisions** section |
| `CHOICES.md` | Model, schema, API decision (with AI critique noted) |
| README | 5-command setup, pipeline instructions |
| Test prompt blocks | `# PROMPT:` / `# CHANGES MADE:` per file |

**Compose profiles**

```bash
docker compose up --build                    # API
docker compose --profile dashboard up        # + live dashboard
docker compose --profile pipeline up         # + batch pipeline
```

---

## Phase 5 — Validation & polish ✅

| Activity | Method |
|----------|--------|
| Schema validation | JSON Schema or pydantic on all emitted events |
| Idempotency | Duplicate ingest test |
| Self-eval | Compare entry counts vs manual spot-check on clip |
| Clean machine | Fresh `docker compose up` on VM |
| Video follow-up prep | Ensure CHOICES.md matches actual code paths |

---

## Risk register & mitigations

| Risk | Mitigation |
|------|------------|
| Imperfect detection | Keep confidence; tune thresholds; document trade-offs in CHOICES.md |
| Cross-camera double count | Entry camera owns ENTRY/EXIT; floor cam for zones only |
| No 7-day history | Seed baseline from current day morning window |
| GPU unavailable | YOLOv8n on CPU; process subset of frames (skip-frame) |
| POS schema mismatch | Adapter script for Brigade CSV → standard columns |
| Time budget | Prioritize A+B gate; dashboard as bonus if time |

---

## Suggested approval checkpoints

All phases implemented. Run `docker compose up --build`, then `python scripts/seed_sample.py`.
