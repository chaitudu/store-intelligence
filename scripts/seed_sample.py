"""Load sample events into the API database via ingest."""

import asyncio
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.emit import read_jsonl


async def main(api_url: str = "http://127.0.0.1:8000/events/ingest") -> None:
    path = Path("data/sample/sample_events.jsonl")
    if not path.exists():
        print(f"Missing {path}")
        print("Paste sample_events.jsonl from the challenge ZIP, or run:")
        print("  python -m pipeline.detect --demo --output data/sample/sample_events.jsonl")
        sys.exit(1)
    events = read_jsonl(path)
    payload = {
        "events": [
            e.model_dump(mode="json")
            | {"event_id": str(e.event_id), "event_type": e.event_type.value}
            for e in events
        ]
    }
    async with httpx.AsyncClient() as client:
        r = await client.post(api_url, json=payload, timeout=60.0)
        r.raise_for_status()
        print(r.json())


if __name__ == "__main__":
    url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000/events/ingest"
    asyncio.run(main(url))
