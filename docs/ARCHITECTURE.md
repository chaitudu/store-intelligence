# Store Intelligence — Architecture

## System context

Apex Retail needs offline store analytics comparable to online session tracking. This system closes the loop from **raw CCTV** to **conversion rate** and operational alerts.

**North star metric:**  
`conversion_rate = unique_visitors_who_purchased / unique_visitors`  
(session-based, staff excluded, re-entries not double-counted in funnel)

---

## High-level architecture diagram

```mermaid
flowchart TB
    subgraph Input["Input layer"]
        CCTV["Raw CCTV clips<br/>Entry · Floor · Billing"]
        LAYOUT["store_layout.json<br/>zones · cameras · hours"]
        POS["pos_transactions.csv<br/>time-window correlation"]
    end

    subgraph Pipeline["Detection pipeline (offline / stream)"]
        DET["detect.py<br/>YOLOv8 person detection"]
        TRK["tracker.py<br/>ByteTrack + session Re-ID"]
        ZON["zones.py<br/>polygon ROI · dwell timers"]
        STF["staff.py<br/>uniform / heuristics"]
        QUE["queue.py<br/>billing queue depth"]
        EMIT["emit.py<br/>schema-valid JSONL events"]
    end

    subgraph Stream["Event stream"]
        JSONL["events.jsonl / HTTP batch"]
    end

    subgraph API["Intelligence API (FastAPI)"]
        ING["POST /events/ingest<br/>validate · dedup · persist"]
        DB[("SQLite<br/>events · sessions")]
        MET["GET /metrics"]
        FUN["GET /funnel"]
        HMP["GET /heatmap"]
        ANO["GET /anomalies"]
        HLT["GET /health"]
    end

    subgraph Consumer["Consumers"]
        DASH["dashboard/<br/>Rich terminal or web UI"]
        OPS["On-call / reviewers"]
    end

    CCTV --> DET
    LAYOUT --> ZON
    DET --> TRK
    TRK --> ZON
    TRK --> STF
    ZON --> QUE
    ZON --> EMIT
    STF --> EMIT
    QUE --> EMIT
    EMIT --> JSONL
    JSONL --> ING
    ING --> DB
    POS --> MET
    DB --> MET
    DB --> FUN
    DB --> HMP
    DB --> ANO
    DB --> HLT
    MET --> DASH
    FUN --> DASH
    HMP --> DASH
    ANO --> DASH
    HLT --> OPS
    MET --> OPS
```

---

## Component responsibilities

| Layer | Component | Responsibility |
|-------|-----------|----------------|
| Detection | `pipeline/detect.py` | Frame decode, YOLO person boxes, confidence preserved |
| Tracking | `pipeline/tracker.py` | ByteTrack IDs, cross-frame continuity, visitor session tokens |
| Zones | `pipeline/zones.py` | ENTRY/EXIT lines, ZONE_ENTER/EXIT/DWELL from polygons |
| Staff | `pipeline/staff.py` | Flag `is_staff`; exclude from customer metrics |
| Queue | `pipeline/queue.py` | `BILLING_QUEUE_JOIN` / `ABANDON` + `metadata.queue_depth` |
| Events | `pipeline/emit.py` | UUID events, ISO timestamps, catalogue compliance |
| Ingest | `app/ingestion.py` | Batch ≤500, idempotent `event_id`, partial success |
| Sessions | `app/database.py` | Visitor sessions, funnel unit of work |
| Metrics | `app/metrics.py` | Visitors, conversion, dwell, queue, abandonment |
| Funnel | `app/funnel.py` | Entry → zone → billing → purchase; no re-entry double count |
| Heatmap | `app/heatmap.py` | Zone frequency + dwell normalized 0–100 |
| Anomalies | `app/anomalies.py` | Queue spike, conversion drop, dead zone |
| Health | `app/health.py` | Per-store last event, `STALE_FEED` if lag > 10 min |

---

## Event flow (sequence)

```mermaid
sequenceDiagram
    participant V as CCTV video
    participant P as Pipeline
    participant A as API ingest
    participant D as SQLite
    participant C as Client

    V->>P: frames @ 15fps
    P->>P: detect + track + zone logic
    P->>A: POST /events/ingest (batch)
    A->>D: INSERT OR IGNORE by event_id
    C->>A: GET /stores/{id}/metrics
    A->>D: aggregate sessions (exclude staff)
    A->>C: JSON metrics + funnel + heatmap
```

---

## Deployment topology (Docker Compose)

```mermaid
flowchart LR
    subgraph compose["docker compose"]
        API["service: api<br/>:8000"]
        DASH["service: dashboard<br/>profile: dashboard"]
        PIPE["service: pipeline<br/>profile: pipeline"]
    end

    HOST["Host volumes<br/>./data ./config ./logs"]
    HOST --> API
    HOST --> PIPE
    PIPE -->|ingest HTTP| API
    DASH -->|poll metrics| API
```

- **Default profile:** API only (`docker compose up`).
- **`dashboard` profile:** live terminal UI polling API.
- **`pipeline` profile:** batch/simulated-real-time event emission into ingest.

---

## Data model (conceptual)

```mermaid
erDiagram
    EVENTS {
        string event_id PK
        string store_id
        string camera_id
        string visitor_id
        string event_type
        datetime timestamp
        string zone_id
        int dwell_ms
        bool is_staff
        float confidence
        json metadata
    }
    VISITOR_SESSIONS {
        string visitor_id PK
        string store_id
        datetime started_at
        datetime ended_at
        bool is_staff
        bool converted
    }
    EVENTS }o--|| VISITOR_SESSIONS : belongs_to
```

---

## Cross-cutting concerns

| Concern | Approach |
|---------|----------|
| Idempotency | Unique `event_id`; ingest uses upsert/ignore |
| Staff | `is_staff=true` filtered in all customer aggregates |
| Re-entry | `REENTRY` event; funnel counts one session per visit arc |
| Conversion | POS match: billing zone within 5 min before `transaction` timestamp |
| Zero traffic | APIs return zeros, not null; no 5xx on empty store |
| Logging | `structlog`: `trace_id`, `store_id`, `endpoint`, `latency_ms`, `event_count` |
| Errors | DB down → 503 structured JSON; no stack traces to clients |

---

## Repository layout

```
store-intelligence/
├── pipeline/          # CV: detect, track, zones, emit
├── app/               # FastAPI intelligence layer
├── dashboard/         # Live metrics UI (Part E)
├── tests/             # pytest + prompt headers
├── config/            # store_layout.json, camera zones
├── data/              # videos, POS, generated events (gitignored)
├── scripts/           # DB init, one-off utilities
├── docs/              # ARCHITECTURE, DESIGN, CHOICES, plan
├── Dockerfile         # API image
├── Dockerfile.pipeline
├── docker-compose.yml
└── requirements.txt
```

---

## Brigade Bangalore mapping (your assets)

| Asset | Challenge mapping |
|-------|-------------------|
| `Brigade_Bangalore_*.csv` | POS source → normalize to `pos_transactions.csv` schema |
| `Brigade Road - Store layout.xlsx` | Input to author `config/store_layout.json` zone polygons |
| Store code `ST1008` | Map to challenge `store_id` (e.g. `STORE_BLR_002`) in layout config |

Phase 2 will define camera ROI polygons from the layout spreadsheet and clip filenames.
