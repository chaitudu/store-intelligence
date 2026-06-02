# PROMPT: Smoke test health endpoint returns 200 with store map.
# CHANGES MADE: Updated for Phase 1+ health schema (status, stores).

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_200() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert "status" in body
    assert "stores" in body
