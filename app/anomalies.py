"""GET /stores/{id}/anomalies — operational alerts (Purplle spec)."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.baseline import conversion_baseline
from app.database import get_db
from app.metrics import compute_metrics
from app.models import AnomaliesResponse, AnomalyItem, EventType
from app.repository import fetch_store_events
from app.sessions import build_sessions, customer_sessions

router = APIRouter(tags=["anomalies"])

QUEUE_DEPTH_WARN = 4.0
DEAD_ZONE_MINUTES = 30


def _aware(ts: datetime) -> datetime:
    if ts.tzinfo is None:
        return ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc)


@router.get("/stores/{store_id}/anomalies", response_model=AnomaliesResponse)
async def store_anomalies(
    store_id: str,
    start: datetime | None = Query(None),
    end: datetime | None = Query(None),
    db: AsyncSession = Depends(get_db),
) -> AnomaliesResponse:
    events = await fetch_store_events(db, store_id, start, end)
    metrics = compute_metrics(store_id, events)
    sessions = customer_sessions(build_sessions(events))
    now = datetime.now(timezone.utc)
    anomalies: list[AnomalyItem] = []

    baseline = conversion_baseline(events, store_id, reference=now)
    if (
        metrics.unique_visitors_excluding_staff >= 5
        and metrics.conversion_rate < baseline * 0.7
    ):
        anomalies.append(
            AnomalyItem(
                severity="WARN",
                anomaly_type="CONVERSION_DROP",
                message=(
                    f"Conversion rate {metrics.conversion_rate:.1%} is below "
                    f"7-day baseline {baseline:.1%}"
                ),
                suggested_action="Review staffing at billing and in-store promotions",
                detected_at=now,
            )
        )

    if metrics.avg_queue_depth >= QUEUE_DEPTH_WARN:
        anomalies.append(
            AnomalyItem(
                severity="CRITICAL",
                anomaly_type="BILLING_QUEUE_SPIKE",
                message=f"Average billing queue depth is {metrics.avg_queue_depth:.1f}",
                suggested_action="Open additional billing counter or redirect floor staff",
                detected_at=now,
            )
        )

    if metrics.queue_abandonment_rate >= 0.25 and metrics.unique_visitors_excluding_staff >= 3:
        anomalies.append(
            AnomalyItem(
                severity="WARN",
                anomaly_type="queue_abandonment",
                message=f"Queue abandonment rate is {metrics.queue_abandonment_rate:.1%}",
                suggested_action="Reduce wait time at billing counter",
                detected_at=now,
            )
        )

    if events:
        ref_time = max(_aware(e.timestamp) for e in events)
        cutoff = ref_time - timedelta(minutes=DEAD_ZONE_MINUTES)
        zone_last_visit: dict[str, datetime] = {}
        for e in events:
            if e.is_staff or not e.zone_id or e.zone_id in ("ENTRY_LINE", "BILLING"):
                continue
            if e.event_type in (EventType.ZONE_ENTER, EventType.ZONE_DWELL):
                zone_last_visit[e.zone_id] = max(
                    zone_last_visit.get(e.zone_id, cutoff), _aware(e.timestamp)
                )
        for zone_id, last_at in zone_last_visit.items():
            if last_at < cutoff and len(sessions) >= 5:
                anomalies.append(
                    AnomalyItem(
                        severity="INFO",
                        anomaly_type="dead_zone",
                        message=f"Zone {zone_id}: no visits in the last {DEAD_ZONE_MINUTES} minutes",
                        suggested_action="Consider remerchandising or signage in low-traffic aisle",
                        detected_at=now,
                    )
                )

    if not events:
        anomalies.append(
            AnomalyItem(
                severity="INFO",
                anomaly_type="no_data",
                message="No events ingested for this store in the selected period",
                suggested_action="Verify CCTV pipeline and ingest connectivity",
                detected_at=now,
            )
        )

    return AnomaliesResponse(store_id=store_id, anomalies=anomalies)
