"""End-to-end validation: pipeline -> ingest -> metrics summary."""

import asyncio
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import init_db
from app.metrics import compute_metrics
from app.models import EventType
from app.repository import fetch_store_events
from pipeline.emit import read_jsonl, write_jsonl
from pipeline.runner import run_pipeline

STORE_ID = "STORE_BLR_002"
EVENTS_PATH = Path("data/events/events.jsonl")
VIDEO_DIR = Path("data/videos")


async def ingest_to_db(events_path: Path) -> None:
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.database import EventRow, get_session_factory
    from app.models import StoreEvent

    events = read_jsonl(events_path)
    factory = get_session_factory()
    async with factory() as db:
        for e in events:
            existing = await db.get(EventRow, str(e.event_id))
            if existing:
                continue
            db.add(
                EventRow(
                    event_id=str(e.event_id),
                    store_id=e.store_id,
                    camera_id=e.camera_id,
                    visitor_id=e.visitor_id,
                    event_type=e.event_type.value,
                    timestamp=e.timestamp,
                    zone_id=e.zone_id,
                    dwell_ms=e.dwell_ms,
                    is_staff=e.is_staff,
                    confidence=e.confidence,
                    metadata_json=e.metadata,
                )
            )
        await db.commit()


async def main() -> None:
    print("=== E2E Validation ===\n")
    print("Step 1: Running detection pipeline on data/videos/ ...")
    events = run_pipeline(
        VIDEO_DIR,
        Path("config/store_layout.json"),
        STORE_ID,
        frame_skip=5,
    )
    write_jsonl(events, EVENTS_PATH)

    entry_visitors = {e.visitor_id for e in events if e.event_type == EventType.ENTRY}
    types = Counter(e.event_type.value for e in events)

    print(f"\nStep 2: Events written to {EVENTS_PATH.resolve()}")
    print(f"  Total events: {len(events)}")
    print(f"  Unique visitors (ENTRY): {len(entry_visitors)}")
    print(f"  Event types: {dict(types)}")

    print("\nStep 3: Loading into SQLite and computing metrics ...")
    await init_db()
    await ingest_to_db(EVENTS_PATH)

    from app.database import get_session_factory

    async with get_session_factory()() as db:
        stored = await fetch_store_events(db, STORE_ID)
        metrics = compute_metrics(STORE_ID, stored)

    print(f"\nStep 4: Metrics from ingested events")
    print(json.dumps(metrics.model_dump(mode="json"), indent=2, default=str))
    print("\n=== Done ===")


if __name__ == "__main__":
    asyncio.run(main())
