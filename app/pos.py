"""POS transaction loader and conversion correlation."""

import csv
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.config import get_settings
from app.models import EventType, StoreEvent


@dataclass
class PosTransaction:
    transaction_id: str
    store_id: str
    timestamp: datetime
    amount: float
    payment_method: str | None = None


def _aware(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _parse_ts(value: str) -> datetime:
    value = value.strip()
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    try:
        return _aware(datetime.fromisoformat(value))
    except ValueError:
        return _aware(datetime.strptime(value, "%Y-%m-%d %H:%M:%S"))


def _normalize_store_id(raw: str, legacy_map: dict[str, str]) -> str:
    raw = raw.strip()
    return legacy_map.get(raw, raw)


def load_pos_transactions(path: Path | None = None) -> list[PosTransaction]:
    settings = get_settings()
    p = path or settings.pos_transactions_path
    if not p.exists():
        return []

    legacy_map = {"ST1008": "STORE_BLR_002"}
    rows: list[PosTransaction] = []
    with p.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            store_raw = row.get("store_id") or row.get("store_code") or row.get("StoreCode", "")
            ts_raw = row.get("timestamp") or row.get("transaction_time") or row.get("TransactionTime", "")
            if not store_raw or not ts_raw:
                continue
            amount_raw = (
                row.get("basket_value_inr")
                or row.get("amount")
                or row.get("total")
                or row.get("Amount")
                or "0"
            )
            rows.append(
                PosTransaction(
                    transaction_id=row.get("transaction_id") or row.get("TransactionId") or f"tx-{len(rows)}",
                    store_id=_normalize_store_id(store_raw, legacy_map),
                    timestamp=_parse_ts(ts_raw),
                    amount=float(amount_raw or 0),
                    payment_method=row.get("payment_method") or row.get("PaymentMethod"),
                )
            )
    return rows


def visitors_who_purchased(
    events: list[StoreEvent],
    transactions: list[PosTransaction],
    window_minutes: int | None = None,
) -> set[str]:
    """Match billing activity in the N-minute window before each POS timestamp (per visitor)."""
    settings = get_settings()
    window = timedelta(minutes=window_minutes or settings.pos_billing_window_minutes)
    converted: set[str] = set()

    billing_events = [
        e
        for e in events
        if not e.is_staff
        and e.event_type
        in (
            EventType.BILLING_QUEUE_JOIN,
            EventType.ZONE_ENTER,
            EventType.ZONE_DWELL,
        )
        and (e.zone_id == "BILLING" or e.event_type == EventType.BILLING_QUEUE_JOIN)
    ]
    by_store: dict[str, list[StoreEvent]] = {}
    for e in billing_events:
        by_store.setdefault(e.store_id, []).append(e)

    for tx in transactions:
        tx_ts = _aware(tx.timestamp)
        window_start = tx_ts - window
        candidates = by_store.get(tx.store_id, [])
        best: StoreEvent | None = None
        for e in candidates:
            e_ts = _aware(e.timestamp)
            if window_start <= e_ts <= tx_ts:
                if best is None or e_ts > _aware(best.timestamp):
                    best = e
        if best is not None:
            converted.add(best.visitor_id)
    return converted


def store_conversion_rate(
    events: list[StoreEvent],
    transactions: list[PosTransaction],
    window_minutes: int | None = None,
) -> tuple[int, int]:
    """Return (matched_transactions, unique_entry_visitors) for store-level conversion."""
    settings = get_settings()
    window = timedelta(minutes=window_minutes or settings.pos_billing_window_minutes)
    entry_visitors = {
        e.visitor_id for e in events if e.event_type == EventType.ENTRY and not e.is_staff
    }
    billing_events = [
        e
        for e in events
        if not e.is_staff
        and (
            e.event_type == EventType.BILLING_QUEUE_JOIN
            or (e.zone_id == "BILLING" and e.event_type in (EventType.ZONE_ENTER, EventType.ZONE_DWELL))
        )
    ]
    matched = 0
    for tx in transactions:
        if tx.store_id not in {e.store_id for e in events}:
            continue
        tx_ts = _aware(tx.timestamp)
        window_start = tx_ts - window
        if any(
            e.store_id == tx.store_id and window_start <= _aware(e.timestamp) <= tx_ts
            for e in billing_events
        ):
            matched += 1
    return matched, len(entry_visitors)
