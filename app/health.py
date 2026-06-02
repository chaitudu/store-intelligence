"""GET /health — per-store feed status and staleness."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import distinct, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import EventRow, get_db
from app.models import HealthResponse, StoreHealthDetail
from app.repository import last_event_time

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health_check(db: AsyncSession = Depends(get_db)) -> HealthResponse:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    result = await db.execute(select(distinct(EventRow.store_id)))
    store_ids = [r[0] for r in result.all()]
    if not store_ids:
        store_ids = ["STORE_BLR_002"]

    stores: dict[str, StoreHealthDetail] = {}
    any_stale = False
    for store_id in store_ids:
        last_at = await last_event_time(db, store_id)
        if last_at is None:
            stores[store_id] = StoreHealthDetail(
                last_event_at=None,
                minutes_since_last_event=None,
                feed_status="STALE_FEED",
            )
            any_stale = True
            continue
        if last_at.tzinfo is None:
            last_at = last_at.replace(tzinfo=timezone.utc)
        minutes = (now - last_at.astimezone(timezone.utc)).total_seconds() / 60.0
        stale = minutes > settings.stale_feed_minutes
        if stale:
            any_stale = True
        stores[store_id] = StoreHealthDetail(
            last_event_at=last_at,
            minutes_since_last_event=round(minutes, 2),
            feed_status="STALE_FEED" if stale else "OK",
        )

    status = "degraded" if any_stale else "healthy"
    if not any(s.last_event_at for s in stores.values()):
        status = "starting"
    return HealthResponse(status=status, stores=stores)
