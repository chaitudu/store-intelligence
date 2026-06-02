"""Shared pytest fixtures."""

import pytest
from fastapi.testclient import TestClient

import app.database as db_module
from app.config import get_settings
from app.database import init_db
from app.main import app


@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db_path}")
    get_settings.cache_clear()
    db_module._engine = None
    db_module._session_factory = None
    import asyncio

    asyncio.run(init_db())
    yield
    db_module._engine = None
    db_module._session_factory = None


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def sample_events():
    from pipeline.emit import generate_demo_events

    return generate_demo_events()
