"""POST /events/ingest — batch validate, deduplicate, persist."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import EventRow, get_db
from app.logging_config import get_logger
from app.models import IngestError, IngestRequest, IngestResponse, StoreEvent

router = APIRouter(tags=["ingestion"])
log = get_logger("ingestion")


@router.post("/events/ingest", response_model=IngestResponse)
async def ingest_events(
    body: IngestRequest,
    db: AsyncSession = Depends(get_db),
) -> IngestResponse:
    settings = get_settings()
    if len(body.events) > settings.ingest_batch_max:
        raise HTTPException(
            status_code=400,
            detail=f"Batch exceeds maximum of {settings.ingest_batch_max} events",
        )

    accepted = duplicates = rejected = 0
    errors: list[IngestError] = []

    for idx, event in enumerate(body.events):
        try:
            validated = StoreEvent.model_validate(event.model_dump())
        except ValidationError as exc:
            rejected += 1
            errors.append(
                IngestError(
                    index=idx,
                    event_id=str(getattr(event, "event_id", None)),
                    reason=str(exc.errors()[0]["msg"]),
                )
            )
            continue

        existing = await db.execute(
            select(EventRow.event_id).where(EventRow.event_id == str(validated.event_id))
        )
        if existing.scalar_one_or_none():
            duplicates += 1
            continue

        db.add(
            EventRow(
                event_id=str(validated.event_id),
                store_id=validated.store_id,
                camera_id=validated.camera_id,
                visitor_id=validated.visitor_id,
                event_type=validated.event_type.value,
                timestamp=validated.timestamp,
                zone_id=validated.zone_id,
                dwell_ms=validated.dwell_ms,
                is_staff=validated.is_staff,
                confidence=validated.confidence,
                metadata_json=validated.metadata,
            )
        )
        accepted += 1

    await db.commit()
    log.info(
        "ingest_completed",
        accepted=accepted,
        duplicates=duplicates,
        rejected=rejected,
        store_id=body.events[0].store_id if body.events else None,
    )
    return IngestResponse(
        accepted=accepted,
        duplicates=duplicates,
        rejected=rejected,
        errors=errors,
    )
