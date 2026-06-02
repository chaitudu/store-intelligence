"""Pydantic event schema — Purplle Tech Challenge 2026."""

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class EventType(str, Enum):
    ENTRY = "ENTRY"
    EXIT = "EXIT"
    REENTRY = "REENTRY"
    ZONE_ENTER = "ZONE_ENTER"
    ZONE_EXIT = "ZONE_EXIT"
    ZONE_DWELL = "ZONE_DWELL"
    BILLING_QUEUE_JOIN = "BILLING_QUEUE_JOIN"
    BILLING_QUEUE_ABANDON = "BILLING_QUEUE_ABANDON"


class StoreEvent(BaseModel):
    event_id: UUID
    store_id: str
    camera_id: str
    visitor_id: str
    event_type: EventType
    timestamp: datetime
    zone_id: str | None = None
    dwell_ms: int | None = None
    is_staff: bool = False
    confidence: float = Field(ge=0.0, le=1.0)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("timestamp", mode="before")
    @classmethod
    def parse_timestamp(cls, v: object) -> object:
        if isinstance(v, str):
            return datetime.fromisoformat(v.replace("Z", "+00:00"))
        return v


class IngestRequest(BaseModel):
    events: list[StoreEvent] = Field(min_length=1)


class IngestError(BaseModel):
    index: int
    event_id: str | None = None
    reason: str


class IngestResponse(BaseModel):
    accepted: int
    duplicates: int
    rejected: int
    errors: list[IngestError] = Field(default_factory=list)


class MetricsResponse(BaseModel):
    store_id: str
    unique_visitors: int
    unique_visitors_excluding_staff: int
    staff_count: int
    conversion_rate: float
    avg_dwell_seconds: float
    avg_queue_depth: float
    queue_abandonment_rate: float
    total_entries: int
    total_exits: int
    reentries: int
    period_start: datetime | None = None
    period_end: datetime | None = None


class FunnelStage(BaseModel):
    stage: str
    count: int
    drop_off_pct: float


class FunnelResponse(BaseModel):
    store_id: str
    stages: list[FunnelStage]
    total_sessions: int


class HeatmapZone(BaseModel):
    zone_id: str
    label: str
    intensity: int = Field(ge=0, le=100)
    visit_count: int
    avg_dwell_seconds: float


class HeatmapResponse(BaseModel):
    store_id: str
    zones: list[HeatmapZone]
    data_confidence: str


class AnomalyItem(BaseModel):
    severity: str
    anomaly_type: str
    message: str
    suggested_action: str
    detected_at: datetime


class AnomaliesResponse(BaseModel):
    store_id: str
    anomalies: list[AnomalyItem]


class StoreHealthDetail(BaseModel):
    last_event_at: datetime | None
    minutes_since_last_event: float | None
    feed_status: str


class HealthResponse(BaseModel):
    status: str
    stores: dict[str, StoreHealthDetail]
