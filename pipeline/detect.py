"""YOLOv8 person detection + video processing CLI."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Allow `python -m pipeline.detect` from repo root
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.emit import generate_demo_events, write_jsonl
from pipeline.layout import load_layout, zones_for_camera
from pipeline.runner import process_video_file, run_pipeline


def main() -> None:
    parser = argparse.ArgumentParser(description="Store Intelligence CV pipeline")
    parser.add_argument("--video-dir", type=Path, default=Path("data/videos"))
    parser.add_argument("--output", type=Path, default=Path("data/events/events.jsonl"))
    parser.add_argument("--layout", type=Path, default=Path("config/store_layout.json"))
    parser.add_argument("--store-id", default="STORE_BLR_002")
    parser.add_argument("--ingest-url", default="")
    parser.add_argument("--demo", action="store_true", help="Generate synthetic events")
    parser.add_argument("--frame-skip", type=int, default=3)
    parser.add_argument(
        "--max-frames",
        type=int,
        default=None,
        help="Max sampled frames per video (optional, for faster runs)",
    )
    args = parser.parse_args()

    if args.demo or not any(args.video_dir.glob("*.mp4")) and not any(args.video_dir.glob("*.avi")):
        events = generate_demo_events(store_id=args.store_id)
        write_jsonl(events, args.output)
        print(f"Demo mode: wrote {len(events)} events to {args.output}")
        if args.ingest_url:
            _ingest_http(events, args.ingest_url)
        return

    events = run_pipeline(
        video_dir=args.video_dir,
        layout_path=args.layout,
        store_id=args.store_id,
        frame_skip=args.frame_skip,
        max_frames=args.max_frames,
    )
    write_jsonl(events, args.output)
    visitors = len({e.visitor_id for e in events if e.event_type.value == "ENTRY"})
    print(f"Wrote {len(events)} events ({visitors} unique ENTRY visitors) to {args.output}")
    if args.ingest_url:
        _ingest_http(events, args.ingest_url)


def _ingest_http(events, url: str) -> None:
    import httpx

    batch_size = 100
    for i in range(0, len(events), batch_size):
        chunk = events[i : i + batch_size]
        payload = {"events": [e.model_dump(mode="json") for e in chunk]}
        for e in payload["events"]:
            e["event_id"] = str(e["event_id"])
            e["event_type"] = e["event_type"].value if hasattr(e["event_type"], "value") else e["event_type"]
        r = httpx.post(url, json=payload, timeout=60.0)
        r.raise_for_status()
        print(f"Ingested batch {i // batch_size + 1}: {r.json()}")


if __name__ == "__main__":
    main()
