# PROMPT: Heatmap returns zone intensities 0-100 and data_confidence flag.
# CHANGES MADE: Phase 3 heatmap tests.

from tests.test_ingestion import _payload


def test_heatmap_after_ingest(client, sample_events) -> None:
    client.post("/events/ingest", json=_payload(sample_events))
    r = client.get("/stores/STORE_BLR_002/heatmap")
    assert r.status_code == 200
    body = r.json()
    assert body["data_confidence"] in ("high", "low")
    for z in body["zones"]:
        assert 0 <= z["intensity"] <= 100
