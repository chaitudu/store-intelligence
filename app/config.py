"""Application settings — env-based configuration."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite+aiosqlite:///./data/store_intelligence.db"
    store_layout_path: Path = Path("config/store_layout.json")
    pos_transactions_path: Path = Path("data/pos_transactions.csv")
    log_level: str = "INFO"
    stale_feed_minutes: int = 10
    ingest_batch_max: int = 500
    pos_billing_window_minutes: int = 5
    heatmap_low_confidence_sessions: int = 20


@lru_cache
def get_settings() -> Settings:
    return Settings()
