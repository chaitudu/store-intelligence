# PROMPT: Metrics endpoint returns valid JSON with zeros when empty and real counts after ingest.
# CHANGES MADE: Phase 3 metrics tests.

from tests.test_ingestion import _payload


def test_metrics_empty_store(client) -> None:
    r = client.get("/stores/STORE_BLR_002/metrics")
    assert r.status_code == 200
    body = r.json()
    assert body["unique_visitors"] == 0
    assert body["conversion_rate"] == 0.0


def test_metrics_after_ingest(client, sample_events) -> None:
    client.post("/events/ingest", json=_payload(sample_events))
    r = client.get("/stores/STORE_BLR_002/metrics")
    assert r.status_code == 200
    body = r.json()
    assert body["unique_visitors"] > 0
    assert body["total_entries"] > 0
    assert "conversion_rate" in body
