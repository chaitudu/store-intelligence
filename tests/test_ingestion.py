# PROMPT: Test batch ingest idempotency and malformed event rejection.
# CHANGES MADE: Phase 1 ingestion tests with duplicate and invalid payloads.

from uuid import uuid4


def _payload(events):
    return {
        "events": [
            e.model_dump(mode="json")
            | {"event_id": str(e.event_id), "event_type": e.event_type.value}
            for e in events
        ]
    }


def test_ingest_accepts_valid_batch(client, sample_events) -> None:
    batch = sample_events[:5]
    r = client.post("/events/ingest", json=_payload(batch))
    assert r.status_code == 200
    data = r.json()
    assert data["accepted"] == 5
    assert data["rejected"] == 0


def test_ingest_idempotent_duplicate(client, sample_events) -> None:
    ev = sample_events[0]
    r1 = client.post("/events/ingest", json=_payload([ev]))
    r2 = client.post("/events/ingest", json=_payload([ev]))
    assert r1.json()["accepted"] == 1
    assert r2.json()["duplicates"] == 1
    assert r2.json()["accepted"] == 0


def test_ingest_rejects_malformed(client) -> None:
    bad = {
        "events": [
            {
                "event_id": str(uuid4()),
                "store_id": "STORE_BLR_002",
                "camera_id": "CAM_ENTRY_01",
                "visitor_id": "v1",
                "event_type": "ENTRY",
                "timestamp": "not-a-date",
                "confidence": 0.9,
            }
        ]
    }
    r = client.post("/events/ingest", json=bad)
    assert r.status_code == 422


def test_ingest_batch_limit(client, sample_events) -> None:
    from app.config import get_settings

    max_n = get_settings().ingest_batch_max
    batch = sample_events * ((max_n // len(sample_events)) + 2)
    r = client.post("/events/ingest", json=_payload(batch[: max_n + 1]))
    assert r.status_code == 400
