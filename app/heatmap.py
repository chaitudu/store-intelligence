"""GET /stores/{id}/heatmap — zone intensity normalized 0–100."""

import json
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.models import EventType, HeatmapResponse, HeatmapZone
from app.repository import fetch_store_events
from app.sessions import build_sessions, customer_sessions

router = APIRouter(tags=["heatmap"])


def _load_zone_labels(store_id: str) -> dict[str, str]:
    settings = get_settings()
    path = settings.store_layout_path
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    for store in data.get("stores", []):
        if store.get("store_id") == store_id:
            return {z["zone_id"]: z.get("label", z["zone_id"]) for z in store.get("zones", [])}
    return {}


@router.get("/stores/{store_id}/heatmap", response_model=HeatmapResponse)
async def store_heatmap(
    store_id: str,
    start: datetime | None = Query(None),
    end: datetime | None = Query(None),
    db: AsyncSession = Depends(get_db),
) -> HeatmapResponse:
    settings = get_settings()
    events = await fetch_store_events(db, store_id, start, end)
    sessions = customer_sessions(build_sessions(events))
    labels = _load_zone_labels(store_id)

    zone_visits: dict[str, int] = {}
    zone_dwell_ms: dict[str, list[int]] = {}
    for e in events:
        if e.is_staff or not e.zone_id or e.zone_id in ("ENTRY_LINE",):
            continue
        if e.event_type in (EventType.ZONE_ENTER, EventType.ZONE_DWELL):
            zone_visits[e.zone_id] = zone_visits.get(e.zone_id, 0) + 1
            if e.dwell_ms:
                zone_dwell_ms.setdefault(e.zone_id, []).append(e.dwell_ms)

    max_visits = max(zone_visits.values(), default=0)
    zones: list[HeatmapZone] = []
    for zone_id, visits in sorted(zone_visits.items()):
        intensity = int(round((visits / max_visits) * 100)) if max_visits else 0
        dwells = zone_dwell_ms.get(zone_id, [])
        avg_dwell = round(sum(dwells) / len(dwells) / 1000.0, 2) if dwells else 0.0
        zones.append(
            HeatmapZone(
                zone_id=zone_id,
                label=labels.get(zone_id, zone_id),
                intensity=intensity,
                visit_count=visits,
                avg_dwell_seconds=avg_dwell,
            )
        )

    confidence = "high" if len(sessions) >= settings.heatmap_low_confidence_sessions else "low"
    return HeatmapResponse(store_id=store_id, zones=zones, data_confidence=confidence)
