"""Entry/exit lines, zone polygons, dwell timers."""

from dataclasses import dataclass, field
from datetime import datetime

import cv2
import numpy as np

from pipeline.emit import make_event
from pipeline.layout import ZoneConfig


def point_in_polygon(x: float, y: float, polygon: list[list[int]]) -> bool:
    if len(polygon) < 3:
        return False
    pts = np.array(polygon, dtype=np.int32)
    return cv2.pointPolygonTest(pts, (float(x), float(y)), False) >= 0


def _cross_product_sign(p: tuple[float, float], a: list[int], b: list[int]) -> float:
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def crossed_entry_line(
    prev_center: tuple[float, float],
    curr_center: tuple[float, float],
    zone: ZoneConfig,
) -> str | None:
    """Detect segment crossing of entry line; return inbound direction label or opposite."""
    line = zone.entry_line
    if not line:
        return None
    p1, p2 = line["p1"], line["p2"]
    s_prev = _cross_product_sign(prev_center, p1, p2)
    s_curr = _cross_product_sign(curr_center, p1, p2)
    if s_prev == 0 or s_curr == 0:
        return None
    if s_prev * s_curr >= 0:
        return None

    inbound = line.get("inbound_direction", "down")
    dy = curr_center[1] - prev_center[1]
    dx = curr_center[0] - prev_center[0]

    if inbound == "down":
        return "down" if dy > 0 else "up"
    if inbound == "up":
        return "up" if dy < 0 else "down"
    if inbound == "right":
        return "right" if dx > 0 else "left"
    if inbound == "left":
        return "left" if dx < 0 else "right"
    return "down" if dy > 0 else "up"


@dataclass
class ZoneTracker:
    zone_id: str
    entered_at: datetime | None = None
    last_dwell_emit: datetime | None = None
    dwell_threshold_sec: int = 30

    def should_emit_dwell(self, now: datetime) -> bool:
        if self.entered_at is None:
            return False
        if self.last_dwell_emit is None:
            elapsed = (now - self.entered_at).total_seconds()
            return elapsed >= self.dwell_threshold_sec
        return (now - self.last_dwell_emit).total_seconds() >= self.dwell_threshold_sec


@dataclass
class VisitorZoneState:
    active_zones: dict[str, ZoneTracker] = field(default_factory=dict)
    was_inside: dict[str, bool] = field(default_factory=dict)


def process_zone_frame(
    *,
    store_id: str,
    camera_id: str,
    visitor_id: str,
    center: tuple[float, float],
    timestamp: datetime,
    zones: list[ZoneConfig],
    state: VisitorZoneState,
    is_staff: bool,
    confidence: float,
) -> list:
    from app.models import EventType, StoreEvent

    events: list[StoreEvent] = []
    for zone in zones:
        if zone.zone_id == "ENTRY_LINE":
            continue

        inside = point_in_polygon(center[0], center[1], zone.polygon)
        was = state.was_inside.get(zone.zone_id, False)
        state.was_inside[zone.zone_id] = inside

        if inside and not was:
            state.active_zones[zone.zone_id] = ZoneTracker(
                zone_id=zone.zone_id,
                entered_at=timestamp,
                dwell_threshold_sec=zone.dwell_threshold_sec,
            )
            events.append(
                make_event(
                    store_id=store_id,
                    camera_id=camera_id,
                    visitor_id=visitor_id,
                    event_type=EventType.ZONE_ENTER,
                    timestamp=timestamp,
                    zone_id=zone.zone_id,
                    is_staff=is_staff,
                    confidence=confidence,
                )
            )
        elif not inside and was:
            state.active_zones.pop(zone.zone_id, None)
            events.append(
                make_event(
                    store_id=store_id,
                    camera_id=camera_id,
                    visitor_id=visitor_id,
                    event_type=EventType.ZONE_EXIT,
                    timestamp=timestamp,
                    zone_id=zone.zone_id,
                    is_staff=is_staff,
                    confidence=confidence,
                )
            )
        elif inside:
            tracker = state.active_zones.get(zone.zone_id)
            if tracker and tracker.should_emit_dwell(timestamp):
                dwell_ms = int((timestamp - tracker.entered_at).total_seconds() * 1000)
                events.append(
                    make_event(
                        store_id=store_id,
                        camera_id=camera_id,
                        visitor_id=visitor_id,
                        event_type=EventType.ZONE_DWELL,
                        timestamp=timestamp,
                        zone_id=zone.zone_id,
                        dwell_ms=dwell_ms,
                        is_staff=is_staff,
                        confidence=confidence,
                    )
                )
                tracker.last_dwell_emit = timestamp
    return events
