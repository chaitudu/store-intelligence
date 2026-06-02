"""Orchestrate video processing across cameras."""

from datetime import datetime, timezone
from pathlib import Path

from app.models import StoreEvent
from pipeline.layout import load_layout, zones_for_camera
from pipeline.tracker import SessionTracker


def resolve_camera_id(video_name: str) -> str:
    """Map filename to layout camera_id."""
    name = video_name.upper().replace(" ", "")
    if "ENTRY" in name or name in ("CAM1", "CAM01", "CAM_1"):
        return "CAM_ENTRY_01"
    if "BILL" in name or name in ("CAM5", "CAM05", "CAM_5"):
        return "CAM_BILLING_01"
    if "FLOOR" in name or any(name.startswith(f"CAM{i}") for i in (2, 3, 4)):
        return "CAM_FLOOR_01"
    # Default: middle cameras as floor, first/last heuristics
    if "CAM" in name:
        import re

        m = re.search(r"CAM\s*(\d+)", name)
        if m:
            n = int(m.group(1))
            if n == 1:
                return "CAM_ENTRY_01"
            if n >= 5:
                return "CAM_BILLING_01"
            return "CAM_FLOOR_01"
    return "CAM_ENTRY_01"


def process_video_file(
    video_path: Path,
    store_id: str,
    camera_id: str,
    zones: list,
    frame_skip: int = 3,
    max_frames: int | None = None,
) -> list[StoreEvent]:
    import cv2
    from ultralytics import YOLO

    model = YOLO("yolov8n.pt")
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return []

    frame_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 1920)
    frame_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 1080)
    is_entry = camera_id == "CAM_ENTRY_01"
    tracker = SessionTracker(
        store_id=store_id, camera_id=camera_id, is_entry_camera=is_entry
    )
    events: list[StoreEvent] = []
    fps = cap.get(cv2.CAP_PROP_FPS) or 15.0
    frame_idx = 0
    base_time = datetime(2026, 3, 15, 10, 0, 0, tzinfo=timezone.utc)

    processed = 0
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        if max_frames is not None and processed >= max_frames:
            break
        if frame_idx % frame_skip != 0:
            frame_idx += 1
            continue

        timestamp = base_time + __import__("datetime").timedelta(seconds=frame_idx / fps)
        results = model.track(frame, persist=True, classes=[0], verbose=False)
        if results and results[0].boxes is not None and results[0].boxes.id is not None:
            boxes = results[0].boxes
            for i in range(len(boxes)):
                tid = int(boxes.id[i].item())
                x1, y1, x2, y2 = boxes.xyxy[i].tolist()
                conf = float(boxes.conf[i].item())
                cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
                crop = frame[int(y1) : int(y2), int(x1) : int(x2)]
                events.extend(
                    tracker.update(
                        track_id=tid,
                        center=(cx, cy),
                        timestamp=timestamp,
                        confidence=conf,
                        zones=zones,
                        is_staff=False,
                        frame_crop=crop,
                    )
                )
        processed += 1
        frame_idx += 1

    cap.release()
    return events


def run_pipeline(
    video_dir: Path,
    layout_path: Path,
    store_id: str,
    frame_skip: int = 3,
    max_frames: int | None = None,
) -> list[StoreEvent]:
    stores = load_layout(layout_path)
    store = stores.get(store_id)
    if not store:
        raise ValueError(f"Unknown store_id: {store_id}")

    all_events: list[StoreEvent] = []
    videos = sorted(video_dir.glob("*.mp4")) + sorted(video_dir.glob("*.avi"))
    for video in videos:
        camera_id = resolve_camera_id(video.stem)
        import cv2

        cap_probe = cv2.VideoCapture(str(video))
        fw = int(cap_probe.get(cv2.CAP_PROP_FRAME_WIDTH) or store.reference_width)
        fh = int(cap_probe.get(cv2.CAP_PROP_FRAME_HEIGHT) or store.reference_height)
        cap_probe.release()
        zones = zones_for_camera(store, camera_id, fw, fh)
        print(f"Processing {video.name} -> {camera_id} {fw}x{fh} (skip={frame_skip})", flush=True)
        clip_events = process_video_file(
            video, store_id, camera_id, zones, frame_skip=frame_skip, max_frames=max_frames
        )
        print(f"  -> {len(clip_events)} events", flush=True)
        all_events.extend(clip_events)
    return sorted(all_events, key=lambda e: e.timestamp)
