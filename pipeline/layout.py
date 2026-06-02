"""Load store_layout.json and scale zones to video resolution."""

import json
from dataclasses import dataclass, replace
from pathlib import Path


@dataclass
class ZoneConfig:
    zone_id: str
    label: str
    camera_id: str
    polygon: list[list[int]]
    entry_line: dict | None = None
    dwell_threshold_sec: int = 30
    is_queue_zone: bool = False


@dataclass
class StoreConfig:
    store_id: str
    store_name: str
    legacy_pos_id: str
    zones: list[ZoneConfig]
    cameras: list[dict]
    reference_width: int = 1920
    reference_height: int = 1080


def _scale_point(x: int, y: int, sx: float, sy: float) -> list[int]:
    return [int(round(x * sx)), int(round(y * sy))]


def scale_zones_for_video(
    zones: list[ZoneConfig],
    frame_width: int,
    frame_height: int,
    ref_width: int,
    ref_height: int,
) -> list[ZoneConfig]:
    """Scale layout coordinates when video size differs from reference_resolution."""
    if frame_width == ref_width and frame_height == ref_height:
        return zones
    sx = frame_width / ref_width
    sy = frame_height / ref_height
    scaled: list[ZoneConfig] = []
    for z in zones:
        poly = [_scale_point(p[0], p[1], sx, sy) for p in z.polygon]
        entry_line = None
        if z.entry_line:
            p1 = _scale_point(z.entry_line["p1"][0], z.entry_line["p1"][1], sx, sy)
            p2 = _scale_point(z.entry_line["p2"][0], z.entry_line["p2"][1], sx, sy)
            entry_line = {
                "p1": p1,
                "p2": p2,
                "inbound_direction": z.entry_line.get("inbound_direction", "down"),
            }
        scaled.append(
            replace(z, polygon=poly, entry_line=entry_line)
        )
    return scaled


def load_layout(path: Path) -> dict[str, StoreConfig]:
    data = json.loads(path.read_text(encoding="utf-8"))
    ref = data.get("reference_resolution", {})
    ref_w = int(ref.get("width", 1920))
    ref_h = int(ref.get("height", 1080))
    stores: dict[str, StoreConfig] = {}
    for s in data.get("stores", []):
        zones = [
            ZoneConfig(
                zone_id=z["zone_id"],
                label=z.get("label", z["zone_id"]),
                camera_id=z["camera_id"],
                polygon=z["polygon"],
                entry_line=z.get("entry_line"),
                dwell_threshold_sec=z.get("dwell_threshold_sec", 30),
                is_queue_zone=z.get("is_queue_zone", False),
            )
            for z in s.get("zones", [])
        ]
        stores[s["store_id"]] = StoreConfig(
            store_id=s["store_id"],
            store_name=s.get("store_name", s["store_id"]),
            legacy_pos_id=s.get("legacy_pos_id", ""),
            zones=zones,
            cameras=s.get("cameras", []),
            reference_width=ref_w,
            reference_height=ref_h,
        )
    return stores


def zones_for_camera(
    store: StoreConfig,
    camera_id: str,
    frame_width: int | None = None,
    frame_height: int | None = None,
) -> list[ZoneConfig]:
    zones = [z for z in store.zones if z.camera_id == camera_id]
    if frame_width and frame_height:
        return scale_zones_for_video(
            zones, frame_width, frame_height, store.reference_width, store.reference_height
        )
    return zones
