"""ByteTrack + visitor session state for event emission."""

from dataclasses import dataclass, field
from datetime import datetime

from app.models import EventType, StoreEvent
from pipeline.emit import make_event
from pipeline.layout import ZoneConfig
from pipeline.queue import QueueState
from pipeline.zones import VisitorZoneState, crossed_entry_line, point_in_polygon, process_zone_frame


@dataclass
class TrackState:
    track_id: int
    visitor_id: str
    last_center: tuple[float, float] | None = None
    has_entered: bool = False
    has_exited: bool = False
    exited_at: datetime | None = None
    is_staff: bool = False
    frames_seen: int = 0
    zone_state: VisitorZoneState = field(default_factory=VisitorZoneState)


class SessionTracker:
    def __init__(
        self,
        store_id: str,
        camera_id: str,
        reentry_gap_sec: int = 300,
        is_entry_camera: bool = False,
    ) -> None:
        self.store_id = store_id
        self.camera_id = camera_id
        self.reentry_gap_sec = reentry_gap_sec
        self.is_entry_camera = is_entry_camera
        self.tracks: dict[int, TrackState] = {}
        self.queue = QueueState()

    def _get_state(self, track_id: int) -> TrackState:
        if track_id not in self.tracks:
            from pipeline.emit import new_visitor_id

            self.tracks[track_id] = TrackState(
                track_id=track_id, visitor_id=new_visitor_id()
            )
        return self.tracks[track_id]

    def _emit_entry(self, state: TrackState, vid: str, timestamp: datetime, confidence: float) -> StoreEvent:
        if state.has_exited and state.exited_at:
            gap = (timestamp - state.exited_at).total_seconds()
            if gap <= self.reentry_gap_sec:
                return make_event(
                    store_id=self.store_id,
                    camera_id=self.camera_id,
                    visitor_id=vid,
                    event_type=EventType.REENTRY,
                    timestamp=timestamp,
                    zone_id="ENTRY_LINE",
                    is_staff=state.is_staff,
                    confidence=confidence,
                )
        return make_event(
            store_id=self.store_id,
            camera_id=self.camera_id,
            visitor_id=vid,
            event_type=EventType.ENTRY,
            timestamp=timestamp,
            zone_id="ENTRY_LINE",
            is_staff=state.is_staff,
            confidence=confidence,
        )

    def _handle_entry_crossing(
        self,
        state: TrackState,
        vid: str,
        center: tuple[float, float],
        timestamp: datetime,
        confidence: float,
        entry_zone: ZoneConfig,
        direction: str,
    ) -> list[StoreEvent]:
        events: list[StoreEvent] = []
        inbound = entry_zone.entry_line.get("inbound_direction", "down") if entry_zone.entry_line else "down"

        if direction == inbound and not state.has_entered:
            events.append(self._emit_entry(state, vid, timestamp, confidence))
            state.has_entered = True
            state.has_exited = False
        elif direction != inbound and state.has_entered and not state.has_exited:
            events.append(
                make_event(
                    store_id=self.store_id,
                    camera_id=self.camera_id,
                    visitor_id=vid,
                    event_type=EventType.EXIT,
                    timestamp=timestamp,
                    zone_id="ENTRY_LINE",
                    is_staff=state.is_staff,
                    confidence=confidence,
                )
            )
            state.has_exited = True
            state.exited_at = timestamp
        return events

    def _entry_fallback(
        self,
        state: TrackState,
        vid: str,
        center: tuple[float, float],
        timestamp: datetime,
        confidence: float,
        entry_zone: ZoneConfig,
    ) -> list[StoreEvent]:
        """First stable detection inside entry zone counts as ENTRY."""
        events: list[StoreEvent] = []
        if not self.is_entry_camera or state.has_entered or state.is_staff:
            return events
        if not point_in_polygon(center[0], center[1], entry_zone.polygon):
            return events
        if state.frames_seen < 2:
            return events
        if state.last_center and abs(center[1] - state.last_center[1]) < 5 and abs(center[0] - state.last_center[0]) < 5:
            return events
        events.append(self._emit_entry(state, vid, timestamp, confidence))
        state.has_entered = True
        state.has_exited = False
        return events

    def update(
        self,
        track_id: int,
        center: tuple[float, float],
        timestamp: datetime,
        confidence: float,
        zones: list[ZoneConfig],
        is_staff: bool,
        frame_crop=None,
    ) -> list[StoreEvent]:
        from pipeline.staff import is_staff_uniform_color

        state = self._get_state(track_id)
        vid = state.visitor_id
        state.frames_seen += 1

        if frame_crop is not None and is_staff_uniform_color(frame_crop):
            state.is_staff = True
        if is_staff:
            state.is_staff = True

        events: list[StoreEvent] = []
        entry_zone = next((z for z in zones if z.zone_id == "ENTRY_LINE"), None)

        if entry_zone and state.last_center is not None:
            direction = crossed_entry_line(state.last_center, center, entry_zone)
            if direction:
                events.extend(
                    self._handle_entry_crossing(
                        state, vid, center, timestamp, confidence, entry_zone, direction
                    )
                )

        if entry_zone:
            events.extend(
                self._entry_fallback(state, vid, center, timestamp, confidence, entry_zone)
            )
            inside_entry = point_in_polygon(center[0], center[1], entry_zone.polygon)
            was_entry = state.zone_state.was_inside.get("ENTRY_LINE", False)
            state.zone_state.was_inside["ENTRY_LINE"] = inside_entry
            if (
                was_entry
                and not inside_entry
                and state.has_entered
                and not state.has_exited
                and not state.is_staff
            ):
                events.append(
                    make_event(
                        store_id=self.store_id,
                        camera_id=self.camera_id,
                        visitor_id=vid,
                        event_type=EventType.EXIT,
                        timestamp=timestamp,
                        zone_id="ENTRY_LINE",
                        is_staff=state.is_staff,
                        confidence=confidence,
                    )
                )
                state.has_exited = True
                state.exited_at = timestamp

        billing_zone = next((z for z in zones if z.is_queue_zone), None)
        if billing_zone:
            inside = point_in_polygon(center[0], center[1], billing_zone.polygon)
            was_in_queue = state.zone_state.was_inside.get("BILLING", False)
            state.zone_state.was_inside["BILLING"] = inside
            if inside and not was_in_queue and not state.is_staff:
                self.queue.join(vid)
                events.append(
                    make_event(
                        store_id=self.store_id,
                        camera_id=self.camera_id,
                        visitor_id=vid,
                        event_type=EventType.BILLING_QUEUE_JOIN,
                        timestamp=timestamp,
                        zone_id="BILLING",
                        is_staff=state.is_staff,
                        confidence=confidence,
                        metadata={"queue_depth": self.queue.depth()},
                    )
                )
            elif not inside and was_in_queue:
                self.queue.leave(vid)
                events.append(
                    make_event(
                        store_id=self.store_id,
                        camera_id=self.camera_id,
                        visitor_id=vid,
                        event_type=EventType.BILLING_QUEUE_ABANDON,
                        timestamp=timestamp,
                        zone_id="BILLING",
                        is_staff=state.is_staff,
                        confidence=confidence,
                    )
                )

        events.extend(
            process_zone_frame(
                store_id=self.store_id,
                camera_id=self.camera_id,
                visitor_id=vid,
                center=center,
                timestamp=timestamp,
                zones=[z for z in zones if z.zone_id != "ENTRY_LINE"],
                state=state.zone_state,
                is_staff=state.is_staff,
                confidence=confidence,
            )
        )
        state.last_center = center
        return events
