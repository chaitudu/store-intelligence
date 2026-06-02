# PROMPT: Funnel stages monotonic drop-off; re-entry sessions counted separately.
# CHANGES MADE: Phase 3 funnel tests.

from tests.test_ingestion import _payload


def test_funnel_stages(client, sample_events) -> None:
    client.post("/events/ingest", json=_payload(sample_events))
    r = client.get("/stores/STORE_BLR_002/funnel")
    assert r.status_code == 200
    stages = {s["stage"]: s for s in r.json()["stages"]}
    assert stages["entry"]["count"] >= stages["purchase"]["count"]
    assert "drop_off_pct" in stages["billing"]
