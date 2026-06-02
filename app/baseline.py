"""Rolling conversion baseline for anomaly detection (7-day window)."""

from datetime import datetime, timedelta, timezone

from app.models import StoreEvent
from app.sessions import build_sessions, customer_sessions


def conversion_baseline(
    events: list[StoreEvent],
    store_id: str,
    reference: datetime | None = None,
    days: int = 7,
) -> float:
    """
    7-day rolling conversion rate for the store.
    If insufficient history, seed from all available events in window.
    """
    ref = reference or datetime.now(timezone.utc)
    if not events:
        return 0.15

    window_start = ref - timedelta(days=days)
    window_events = [
        e
        for e in events
        if e.store_id == store_id and window_start <= _aware(e.timestamp) <= ref
    ]
    if len(window_events) < 10:
        window_events = [e for e in events if e.store_id == store_id]

    from app.pos import load_pos_transactions, visitors_who_purchased

    converted = visitors_who_purchased(window_events, load_pos_transactions())
    sessions = customer_sessions(build_sessions(window_events, converted))
    if not sessions:
        return 0.15
    rate = sum(1 for s in sessions if s.converted) / len(sessions)
    return max(rate, 0.05)


def _aware(ts: datetime) -> datetime:
    if ts.tzinfo is None:
        return ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc)
