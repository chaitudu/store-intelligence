# PROMPT: Implement challenge-style API assertions (ingest, metrics, funnel, health, edge cases).
# CHANGES MADE: Added 10 assertions aligned with Purplle Round 2 problem statement §3.1.

"""
Example assertions from the challenge pack.
Run: pytest tests/assertions.py -v

If the official assertions.py is provided in the ZIP, you may replace this file
or merge additional tests from that file.
"""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app
from pipeline.emit import generate_demo_events

client = TestClient(app)


def _payload(events):
    return {
        "events": [
            e.model_dump(mode="json")
            | {
                "event_id": str(e.event_id),
                "event_type": e.event_type.value,
                "timestamp": e.timestamp.isoformat().replace("+00:00", "Z"),
            }
            for e in events
        ]
    }


@pytest.fixture(autouse=True)
def _use_test_db(tmp_path, monkeypatch):
    import asyncio

    import app.database as db_module
    from app.config import get_settings
    from app.database import init_db

    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path}/assert.db")
    get_settings.cache_clear()
    db_module._engine = None
    db_module._session_factory = None
    asyncio.run(init_db())


def test_assertion_01_docker_health_endpoint():
    """GET /health returns 200 and status field."""
    r = client.get("/health")
    assert r.status_code == 200
    assert "status" in r.json()


def test_assertion_02_ingest_no_5xx_on_valid_batch():
    """POST /events/ingest accepts valid events without 5xx."""
    events = generate_demo_events(count=3)
    r = client.post("/events/ingest", json=_payload(events))
    assert r.status_code == 200
    assert r.status_code < 500


def test_assertion_03_metrics_valid_json_for_store():
    """GET /metrics returns required numeric fields."""
    client.post("/events/ingest", json=_payload(generate_demo_events(count=5)))
    r = client.get("/stores/STORE_BLR_002/metrics")
    assert r.status_code == 200
    body = r.json()
    for key in ("unique_visitors", "conversion_rate", "avg_dwell_seconds", "queue_abandonment_rate"):
        assert key in body
    assert isinstance(body["conversion_rate"], (int, float))


def test_assertion_04_empty_store_returns_zeros_not_null():
    """Zero traffic returns zeros, not null."""
    r = client.get("/stores/STORE_EMPTY_999/metrics")
    assert r.status_code == 200
    body = r.json()
    assert body["unique_visitors"] == 0
    assert body["conversion_rate"] == 0.0


def test_assertion_05_ingest_idempotent_by_event_id():
    """Duplicate event_id is counted as duplicate, not error."""
    ev = generate_demo_events(count=1)[0]
    client.post("/events/ingest", json=_payload([ev]))
    r = client.post("/events/ingest", json=_payload([ev]))
    assert r.json()["duplicates"] >= 1


def test_assertion_06_funnel_session_unit():
    """Funnel returns stages with counts."""
    client.post("/events/ingest", json=_payload(generate_demo_events(count=8)))
    r = client.get("/stores/STORE_BLR_002/funnel")
    assert r.status_code == 200
    stages = r.json()["stages"]
    assert len(stages) >= 4
    assert stages[0]["stage"] == "entry"


def test_assertion_07_heatmap_data_confidence():
    """Heatmap includes data_confidence flag."""
    client.post("/events/ingest", json=_payload(generate_demo_events(count=6)))
    r = client.get("/stores/STORE_BLR_002/heatmap")
    assert r.status_code == 200
    assert r.json()["data_confidence"] in ("high", "low")


def test_assertion_08_anomalies_have_severity_and_action():
    """Anomalies include severity and suggested_action."""
    client.post("/events/ingest", json=_payload(generate_demo_events(count=6)))
    r = client.get("/stores/STORE_BLR_002/anomalies")
    assert r.status_code == 200
    for a in r.json()["anomalies"]:
        assert a["severity"] in ("INFO", "WARN", "CRITICAL")
        assert a["suggested_action"]


def test_assertion_09_staff_excluded_from_customer_metrics():
    """Staff-only visitors should not inflate customer unique count."""
    from app.models import EventType
    from pipeline.emit import make_event
    from datetime import datetime, timezone

    t = datetime(2026, 3, 3, 12, 0, 0, tzinfo=timezone.utc)
    staff_events = [
        make_event(
            store_id="STORE_BLR_002",
            camera_id="CAM_ENTRY_01",
            visitor_id="VIS_staff01",
            event_type=EventType.ENTRY,
            timestamp=t,
            zone_id="ENTRY_LINE",
            is_staff=True,
            confidence=0.9,
        )
    ]
    client.post("/events/ingest", json=_payload(staff_events))
    r = client.get("/stores/STORE_BLR_002/metrics")
    assert r.json()["unique_visitors_excluding_staff"] == 0


def test_assertion_10_schema_fields_on_ingested_event():
    """Ingest accepts challenge schema fields including metadata."""
    from app.models import EventType
    from pipeline.emit import make_event
    from datetime import datetime, timezone

    t = datetime(2026, 3, 3, 14, 22, 10, tzinfo=timezone.utc)
    ev = make_event(
        store_id="STORE_BLR_002",
        camera_id="CAM_FLOOR_01",
        visitor_id="VIS_c8a2f1",
        event_type=EventType.ZONE_DWELL,
        timestamp=t,
        zone_id="SKINCARE",
        dwell_ms=8400,
        confidence=0.91,
        metadata={"queue_depth": None, "sku_zone": "SKINCARE", "session_seq": 5},
    )
    r = client.post("/events/ingest", json=_payload([ev]))
    assert r.status_code == 200
    assert r.json()["accepted"] == 1
