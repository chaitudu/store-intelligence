"""Initialize SQLite schema."""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import init_db


async def main() -> None:
    await init_db()
    print("Database initialized.")


if __name__ == "__main__":
    asyncio.run(main())
