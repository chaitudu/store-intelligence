"""Ingest a JSONL file into the running API (pipeline output or sample_events)."""

import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.emit import read_jsonl


def main() -> None:
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "data/events/events.jsonl")
    api_url = sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:8000/events/ingest"

    if not path.exists():
        print(f"File not found: {path}")
        print("Run pipeline first: python -m pipeline.detect --video-dir data/videos")
        sys.exit(1)

    events = read_jsonl(path)
    batch_size = 500
    total_accepted = 0

    with httpx.Client(timeout=120.0) as client:
        for i in range(0, len(events), batch_size):
            chunk = events[i : i + batch_size]
            payload = {
                "events": [
                    e.model_dump(mode="json")
                    | {
                        "event_id": str(e.event_id),
                        "event_type": e.event_type.value,
                        "timestamp": e.timestamp.isoformat().replace("+00:00", "Z"),
                    }
                    for e in chunk
                ]
            }
            r = client.post(api_url, json=payload)
            r.raise_for_status()
            body = r.json()
            total_accepted += body.get("accepted", 0)
            print(f"Batch {i // batch_size + 1}: {body}")

    print(f"Done. Total accepted: {total_accepted} / {len(events)}")


if __name__ == "__main__":
    main()
