# PROMPT: Anomalies endpoint returns structured alerts with severity and suggested_action.
# CHANGES MADE: Phase 3 anomaly tests.

from tests.test_ingestion import _payload


def test_anomalies_no_data(client) -> None:
    r = client.get("/stores/STORE_BLR_002/anomalies")
    assert r.status_code == 200
    items = r.json()["anomalies"]
    assert any(a["anomaly_type"] == "no_data" for a in items)


def test_anomalies_after_ingest(client, sample_events) -> None:
    client.post("/events/ingest", json=_payload(sample_events))
    r = client.get("/stores/STORE_BLR_002/anomalies")
    assert r.status_code == 200
    for a in r.json()["anomalies"]:
        assert a["severity"] in ("INFO", "WARN", "CRITICAL")
        assert a["suggested_action"]
