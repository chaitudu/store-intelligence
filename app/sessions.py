"""Visitor session builder from event stream."""

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from app.models import EventType, StoreEvent


@dataclass
class VisitorSession:
    session_id: str
    store_id: str
    visitor_id: str
    started_at: datetime
    ended_at: datetime | None = None
    is_staff: bool = False
    converted: bool = False
    is_reentry: bool = False
    entered_zones: set[str] = field(default_factory=set)
    visited_billing: bool = False
    queue_joined: bool = False
    queue_abandoned: bool = False


def build_sessions(
    events: list[StoreEvent],
    converted_visitor_ids: set[str] | None = None,
) -> list[VisitorSession]:
    """Build visit arcs: ENTRY/REENTRY open sessions; EXIT closes."""
    converted = converted_visitor_ids or set()
    by_visitor: dict[str, list[StoreEvent]] = {}
    for ev in sorted(events, key=lambda e: e.timestamp):
        by_visitor.setdefault(ev.visitor_id, []).append(ev)

    sessions: list[VisitorSession] = []
    for visitor_id, visitor_events in by_visitor.items():
        current: VisitorSession | None = None
        visit_index = 0
        for ev in visitor_events:
            if ev.event_type in (EventType.ENTRY, EventType.REENTRY):
                if current and current.ended_at is None:
                    current.ended_at = ev.timestamp
                    sessions.append(current)
                visit_index += 1
                current = VisitorSession(
                    session_id=f"{ev.store_id}:{visitor_id}:{visit_index}",
                    store_id=ev.store_id,
                    visitor_id=visitor_id,
                    started_at=ev.timestamp,
                    is_staff=ev.is_staff,
                    is_reentry=ev.event_type == EventType.REENTRY,
                )
            elif current is None:
                if ev.is_staff:
                    continue
                if ev.event_type not in (
                    EventType.ZONE_ENTER,
                    EventType.ZONE_DWELL,
                    EventType.BILLING_QUEUE_JOIN,
                ):
                    continue
                visit_index += 1
                current = VisitorSession(
                    session_id=f"{ev.store_id}:{visitor_id}:{visit_index}",
                    store_id=ev.store_id,
                    visitor_id=visitor_id,
                    started_at=ev.timestamp,
                    is_staff=ev.is_staff,
                )

            if current is None:
                continue

            if ev.is_staff:
                current.is_staff = True
            if ev.event_type == EventType.EXIT:
                current.ended_at = ev.timestamp
                sessions.append(current)
                current = None
            elif ev.event_type in (EventType.ZONE_ENTER, EventType.ZONE_DWELL):
                if ev.zone_id:
                    current.entered_zones.add(ev.zone_id)
                    if ev.zone_id == "BILLING":
                        current.visited_billing = True
            elif ev.event_type == EventType.BILLING_QUEUE_JOIN:
                current.queue_joined = True
                current.visited_billing = True
            elif ev.event_type == EventType.BILLING_QUEUE_ABANDON:
                current.queue_abandoned = True

        if current is not None:
            sessions.append(current)

    for s in sessions:
        if s.visitor_id in converted:
            s.converted = True
    return sessions


def customer_sessions(sessions: list[VisitorSession]) -> list[VisitorSession]:
    return [s for s in sessions if not s.is_staff]


def funnel_counts(sessions: list[VisitorSession]) -> dict[str, int]:
    customers = customer_sessions(sessions)
    total = len(customers)
    if total == 0:
        return {"entry": 0, "zone_visit": 0, "billing": 0, "purchase": 0}
    zone_visit = sum(1 for s in customers if s.entered_zones - {"ENTRY_LINE", "BILLING"})
    billing = sum(1 for s in customers if s.visited_billing or s.queue_joined)
    purchase = sum(1 for s in customers if s.converted)
    return {
        "entry": total,
        "zone_visit": zone_visit,
        "billing": billing,
        "purchase": purchase,
    }


def avg_dwell_seconds(events: list[StoreEvent], sessions: list[VisitorSession]) -> float:
    dwells = [e.dwell_ms for e in events if e.dwell_ms and e.event_type == EventType.ZONE_DWELL]
    if dwells:
        return round(sum(dwells) / len(dwells) / 1000.0, 2)
    total_sec = 0.0
    count = 0
    for s in sessions:
        if s.is_staff or s.ended_at is None:
            continue
        total_sec += (s.ended_at - s.started_at).total_seconds()
        count += 1
    return round(total_sec / count, 2) if count else 0.0


def filter_events_by_window(
    events: list[StoreEvent],
    start: datetime | None,
    end: datetime | None,
) -> list[StoreEvent]:
    if start is None and end is None:
        return events
    out: list[StoreEvent] = []
    for e in events:
        if start and e.timestamp < start:
            continue
        if end and e.timestamp > end:
            continue
        out.append(e)
    return out
