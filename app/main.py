"""FastAPI entrypoint — Store Intelligence API."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.anomalies import router as anomalies_router
from app.config import get_settings
from app.database import check_db, init_db
from app.funnel import router as funnel_router
from app.health import router as health_router
from app.heatmap import router as heatmap_router
from app.ingestion import router as ingestion_router
from app.logging_config import RequestLoggingMiddleware, configure_logging, get_logger
from app.metrics import router as metrics_router

log = get_logger("main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    settings = get_settings()
    settings.store_layout_path.parent.mkdir(parents=True, exist_ok=True)
    from pathlib import Path

    data_dir = Path("data")
    data_dir.mkdir(parents=True, exist_ok=True)
    if not settings.store_layout_path.exists():
        example = Path("config/store_layout.json.example")
        if example.exists():
            settings.store_layout_path.write_text(
                example.read_text(encoding="utf-8"), encoding="utf-8"
            )
    await init_db()
    log.info("application_started")
    yield
    log.info("application_stopped")


app = FastAPI(
    title="Store Intelligence API",
    description="Purplle Tech Challenge 2026 — offline retail analytics",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(RequestLoggingMiddleware)
app.include_router(health_router)
app.include_router(ingestion_router)
app.include_router(metrics_router)
app.include_router(funnel_router)
app.include_router(heatmap_router)
app.include_router(anomalies_router)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    log.error("unhandled_exception", path=request.url.path, error=str(exc))
    if not await check_db():
        return JSONResponse(
            status_code=503,
            content={
                "error": "service_unavailable",
                "message": "Database is unavailable",
            },
        )
    return JSONResponse(
        status_code=500,
        content={"error": "internal_error", "message": "An unexpected error occurred"},
    )


@app.get("/")
async def root() -> dict:
    return {
        "service": "store-intelligence-api",
        "docs": "/docs",
        "health": "/health",
    }
