"""GET /stores/{id}/metrics — visitor and conversion aggregates."""

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import EventType, MetricsResponse, StoreEvent
from app.pos import load_pos_transactions, store_conversion_rate, visitors_who_purchased
from app.repository import fetch_store_events
from app.sessions import avg_dwell_seconds, build_sessions, customer_sessions

router = APIRouter(tags=["metrics"])


@router.get("/stores/{store_id}/metrics", response_model=MetricsResponse)
async def store_metrics(
    store_id: str,
    start: datetime | None = Query(None),
    end: datetime | None = Query(None),
    db: AsyncSession = Depends(get_db),
) -> MetricsResponse:
    events = await fetch_store_events(db, store_id, start, end)
    return compute_metrics(store_id, events)


def compute_metrics(store_id: str, events: list[StoreEvent]) -> MetricsResponse:
    if not events:
        return MetricsResponse(
            store_id=store_id,
            unique_visitors=0,
            unique_visitors_excluding_staff=0,
            staff_count=0,
            conversion_rate=0.0,
            avg_dwell_seconds=0.0,
            avg_queue_depth=0.0,
            queue_abandonment_rate=0.0,
            total_entries=0,
            total_exits=0,
            reentries=0,
        )

    converted = visitors_who_purchased(events, load_pos_transactions())
    sessions = build_sessions(events, converted)
    customers = customer_sessions(sessions)
    visitor_ids = {e.visitor_id for e in events if e.event_type == EventType.ENTRY}
    customer_ids = {s.visitor_id for s in customers}
    staff_ids = {e.visitor_id for e in events if e.is_staff}

    queue_depths = [
        float(e.metadata.get("queue_depth", 0))
        for e in events
        if e.event_type == EventType.BILLING_QUEUE_JOIN
    ]
    joins = sum(1 for e in events if e.event_type == EventType.BILLING_QUEUE_JOIN and not e.is_staff)
    abandons = sum(
        1 for e in events if e.event_type == EventType.BILLING_QUEUE_ABANDON and not e.is_staff
    )

    purchases = sum(1 for s in customers if s.converted)
    matched_tx, entry_count = store_conversion_rate(events, load_pos_transactions())
    if entry_count > 0 and matched_tx > 0:
        conversion = round(min(matched_tx, entry_count) / entry_count, 4)
    else:
        conversion = round(purchases / len(customers), 4) if customers else 0.0

    return MetricsResponse(
        store_id=store_id,
        unique_visitors=len(visitor_ids),
        unique_visitors_excluding_staff=len(customer_ids),
        staff_count=len(staff_ids),
        conversion_rate=conversion,
        avg_dwell_seconds=avg_dwell_seconds(events, sessions),
        avg_queue_depth=round(sum(queue_depths) / len(queue_depths), 2) if queue_depths else 0.0,
        queue_abandonment_rate=round(abandons / joins, 4) if joins else 0.0,
        total_entries=sum(1 for e in events if e.event_type == EventType.ENTRY),
        total_exits=sum(1 for e in events if e.event_type == EventType.EXIT),
        reentries=sum(1 for e in events if e.event_type == EventType.REENTRY),
        period_start=min(e.timestamp for e in events),
        period_end=max(e.timestamp for e in events),
    )
