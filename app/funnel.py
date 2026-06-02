"""GET /stores/{id}/funnel — session funnel with drop-off."""

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import FunnelResponse, FunnelStage
from app.pos import load_pos_transactions, visitors_who_purchased
from app.repository import fetch_store_events
from app.sessions import build_sessions, funnel_counts

router = APIRouter(tags=["funnel"])


def _drop_off(current: int, previous: int) -> float:
    if previous <= 0:
        return 0.0
    return round(max(0.0, (previous - current) / previous) * 100.0, 2)


@router.get("/stores/{store_id}/funnel", response_model=FunnelResponse)
async def store_funnel(
    store_id: str,
    start: datetime | None = Query(None),
    end: datetime | None = Query(None),
    db: AsyncSession = Depends(get_db),
) -> FunnelResponse:
    events = await fetch_store_events(db, store_id, start, end)
    converted = visitors_who_purchased(events, load_pos_transactions())
    sessions = build_sessions(events, converted)
    counts = funnel_counts(sessions)

    entry = counts["entry"]
    stages = [
        FunnelStage(stage="entry", count=entry, drop_off_pct=0.0),
        FunnelStage(
            stage="zone_visit",
            count=counts["zone_visit"],
            drop_off_pct=_drop_off(counts["zone_visit"], entry),
        ),
        FunnelStage(
            stage="billing",
            count=counts["billing"],
            drop_off_pct=_drop_off(counts["billing"], counts["zone_visit"] or entry),
        ),
        FunnelStage(
            stage="purchase",
            count=counts["purchase"],
            drop_off_pct=_drop_off(counts["purchase"], counts["billing"] or entry),
        ),
    ]
    return FunnelResponse(store_id=store_id, stages=stages, total_sessions=entry)
