"""Event schema validation and JSONL/HTTP emission."""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import secrets
from uuid import uuid4

from app.models import EventType, StoreEvent

_session_counters: dict[str, int] = {}


def new_visitor_id() -> str:
    """Challenge-style visitor token: VIS_<6 hex chars>."""
    return f"VIS_{secrets.token_hex(3)}"


def next_session_seq(visitor_id: str) -> int:
    _session_counters[visitor_id] = _session_counters.get(visitor_id, 0) + 1
    return _session_counters[visitor_id]


def make_event(
    *,
    store_id: str,
    camera_id: str,
    visitor_id: str,
    event_type: EventType,
    timestamp: datetime,
    zone_id: str | None = None,
    dwell_ms: int | None = None,
    is_staff: bool = False,
    confidence: float = 0.85,
    metadata: dict | None = None,
) -> StoreEvent:
    meta = dict(metadata or {})
    if zone_id and "sku_zone" not in meta:
        meta["sku_zone"] = zone_id
    if "session_seq" not in meta:
        meta["session_seq"] = next_session_seq(visitor_id)
    if event_type == EventType.BILLING_QUEUE_JOIN and "queue_depth" not in meta:
        meta["queue_depth"] = 1
    if event_type in (EventType.ENTRY, EventType.EXIT, EventType.REENTRY):
        meta.setdefault("queue_depth", None)
    return StoreEvent(
        event_id=uuid4(),
        store_id=store_id,
        camera_id=camera_id,
        visitor_id=visitor_id,
        event_type=event_type,
        timestamp=timestamp,
        zone_id=zone_id,
        dwell_ms=dwell_ms if dwell_ms is not None else (0 if event_type in (EventType.ENTRY, EventType.EXIT, EventType.REENTRY, EventType.ZONE_ENTER, EventType.ZONE_EXIT, EventType.BILLING_QUEUE_JOIN, EventType.BILLING_QUEUE_ABANDON) else None),
        is_staff=is_staff,
        confidence=confidence,
        metadata=meta,
    )


def write_jsonl(events: list[StoreEvent], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for e in events:
            f.write(e.model_dump_json() + "\n")


def read_jsonl(path: Path) -> list[StoreEvent]:
    events: list[StoreEvent] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                events.append(StoreEvent.model_validate_json(line))
    return events


def generate_demo_events(store_id: str = "STORE_BLR_002", count: int = 12) -> list[StoreEvent]:
    """Synthetic visit paths for demo when no CCTV is available."""
    base = datetime(2026, 3, 15, 11, 0, 0, tzinfo=timezone.utc)
    events: list[StoreEvent] = []
    for i in range(count):
        vid = new_visitor_id()
        t = base + timedelta(minutes=i * 7)
        staff = i % 7 == 0
        events.append(
            make_event(
                store_id=store_id,
                camera_id="CAM_ENTRY_01",
                visitor_id=vid,
                event_type=EventType.ENTRY,
                timestamp=t,
                zone_id="ENTRY_LINE",
                is_staff=staff,
                confidence=0.91,
            )
        )
        if staff:
            continue
        events.append(
            make_event(
                store_id=store_id,
                camera_id="CAM_FLOOR_01",
                visitor_id=vid,
                event_type=EventType.ZONE_ENTER,
                timestamp=t + timedelta(seconds=30),
                zone_id="SKINCARE" if i % 2 == 0 else "MAKEUP",
                confidence=0.88,
            )
        )
        events.append(
            make_event(
                store_id=store_id,
                camera_id="CAM_FLOOR_01",
                visitor_id=vid,
                event_type=EventType.ZONE_DWELL,
                timestamp=t + timedelta(seconds=90),
                zone_id="SKINCARE" if i % 2 == 0 else "MAKEUP",
                dwell_ms=45000,
                confidence=0.86,
            )
        )
        events.append(
            make_event(
                store_id=store_id,
                camera_id="CAM_BILLING_01",
                visitor_id=vid,
                event_type=EventType.BILLING_QUEUE_JOIN,
                timestamp=t + timedelta(minutes=3),
                zone_id="BILLING",
                confidence=0.9,
                metadata={"queue_depth": 2 + (i % 3)},
            )
        )
        if i % 4 == 0:
            events.append(
                make_event(
                    store_id=store_id,
                    camera_id="CAM_BILLING_01",
                    visitor_id=vid,
                    event_type=EventType.BILLING_QUEUE_ABANDON,
                    timestamp=t + timedelta(minutes=5),
                    zone_id="BILLING",
                    confidence=0.84,
                )
            )
        events.append(
            make_event(
                store_id=store_id,
                camera_id="CAM_ENTRY_01",
                visitor_id=vid,
                event_type=EventType.EXIT,
                timestamp=t + timedelta(minutes=8),
                zone_id="ENTRY_LINE",
                confidence=0.92,
            )
        )
        if i % 5 == 0:
            events.append(
                make_event(
                    store_id=store_id,
                    camera_id="CAM_ENTRY_01",
                    visitor_id=vid,
                    event_type=EventType.REENTRY,
                    timestamp=t + timedelta(minutes=20),
                    zone_id="ENTRY_LINE",
                    confidence=0.87,
                )
            )
    return sorted(events, key=lambda e: e.timestamp)
