# PROMPT: Pipeline emits schema-valid demo events when no video present.
# CHANGES MADE: Phase 2 emit module tests.

from pathlib import Path

from pipeline.emit import generate_demo_events, read_jsonl, write_jsonl
from app.models import EventType, StoreEvent


def test_demo_events_validate() -> None:
    events = generate_demo_events(count=3)
    assert len(events) > 0
    for e in events:
        assert isinstance(e, StoreEvent)
        assert 0.0 <= e.confidence <= 1.0


def test_jsonl_roundtrip(tmp_path) -> None:
    events = generate_demo_events(count=2)
    path = tmp_path / "out.jsonl"
    write_jsonl(events, path)
    loaded = read_jsonl(path)
    assert len(loaded) == len(events)
    assert loaded[0].event_type in EventType
