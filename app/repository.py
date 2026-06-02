"""Data access helpers."""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import EventRow
from app.models import EventType, StoreEvent


def _aware(ts: datetime) -> datetime:
    if ts.tzinfo is None:
        return ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc)


def row_to_event(row: EventRow) -> StoreEvent:
    return StoreEvent(
        event_id=row.event_id,
        store_id=row.store_id,
        camera_id=row.camera_id,
        visitor_id=row.visitor_id,
        event_type=EventType(row.event_type),
        timestamp=_aware(row.timestamp),
        zone_id=row.zone_id,
        dwell_ms=row.dwell_ms,
        is_staff=row.is_staff,
        confidence=row.confidence,
        metadata=row.metadata_json or {},
    )


async def fetch_store_events(
    db: AsyncSession,
    store_id: str,
    start: datetime | None = None,
    end: datetime | None = None,
) -> list[StoreEvent]:
    q = select(EventRow).where(EventRow.store_id == store_id).order_by(EventRow.timestamp)
    if start:
        q = q.where(EventRow.timestamp >= start)
    if end:
        q = q.where(EventRow.timestamp <= end)
    result = await db.execute(q)
    return [row_to_event(r) for r in result.scalars().all()]


async def last_event_time(db: AsyncSession, store_id: str) -> datetime | None:
    q = (
        select(EventRow.timestamp)
        .where(EventRow.store_id == store_id)
        .order_by(EventRow.timestamp.desc())
        .limit(1)
    )
    result = await db.execute(q)
    return result.scalar_one_or_none()
