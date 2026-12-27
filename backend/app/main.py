from __future__ import annotations

import logging
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Deque, Dict

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import SQLAlchemyError

from app.api.analytics import router as analytics_router
from app.api.assistant import router as assistant_router
from app.api.experiment import router as experiment_router
from app.api.health import router as health_router
from app.core.config import settings
from app.core.database import engine

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("zippto.api")

_EXPENSIVE_PREFIXES = (
    "/api/experiment",
    "/api/assistant/chat",
    "/api/assistant/feedback",
    "/api/forecast",
    "/api/analytics/customers",
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.validate_startup()
    logger.info(
        "API startup complete | env=%s sqlite_fallback=%s ai_provider=%s",
        settings.active_environment,
        settings.sqlite_fallback_allowed,
        settings.AI_PROVIDER,
    )
    try:
        yield
    finally:
        engine.dispose()
        logger.info("API shutdown complete; database pool disposed.")


def create_app() -> FastAPI:
    application = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="Zippto Night Owl — Late-Night Delivery Intelligence Platform API",
        docs_url="/api/docs" if not settings.is_production else None,
        redoc_url=None,
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "Accept"],
    )

    rate_buckets: Dict[str, Deque[float]] = defaultdict(deque)

    @application.middleware("http")
    async def security_and_observability_middleware(request: Request, call_next):
        content_len = request.headers.get("content-length")
        if content_len and content_len.isdigit() and int(content_len) > settings.MAX_REQUEST_BYTES:
            return JSONResponse(
                status_code=413,
                content={"error": "payload_too_large", "message": "Request body exceeds maximum allowed size."},
            )

        path = request.url.path
        if settings.RATE_LIMIT_ENABLED and path.startswith("/api/") and path not in {"/api/health", "/api/ready"}:
            client_ip = request.client.host if request.client else "unknown"
            is_expensive = any(path.startswith(p) for p in _EXPENSIVE_PREFIXES)
            limit = settings.EXPENSIVE_RATE_LIMIT_PER_MINUTE if is_expensive else settings.RATE_LIMIT_PER_MINUTE
            bucket_key = f"{client_ip}:{'exp' if is_expensive else 'std'}"
            now = time.monotonic()
            q = rate_buckets[bucket_key]
            while q and now - q[0] > 60.0:
                q.popleft()
            if len(q) >= limit:
                logger.warning("Rate limit exceeded | path=%s bucket=%s", path, bucket_key)
                return JSONResponse(
                    status_code=429,
                    content={"error": "rate_limit_exceeded", "message": "Too many requests. Please retry shortly."},
                )
            q.append(now)

        t0 = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        if elapsed_ms > 2000.0:
            logger.warning("Slow API endpoint | path=%s status=%s elapsed_ms=%.1f", path, response.status_code, elapsed_ms)
        return response

    @application.exception_handler(SQLAlchemyError)
    async def sqlalchemy_exception_handler(_request: Request, _exc: SQLAlchemyError) -> JSONResponse:
        logger.error("Database error encountered on API request.")
        return JSONResponse(
            status_code=503,
            content={
                "error": "database_unavailable",
                "message": "Database connection or query failed.",
            },
        )

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, _exc: Exception) -> JSONResponse:
        logger.error("Unhandled internal error encountered on API request.")
        return JSONResponse(
            status_code=500,
            content={
                "error": "internal_server_error",
                "message": "An unexpected internal error occurred.",
            },
        )

    application.include_router(health_router, prefix=settings.API_PREFIX)
    application.include_router(analytics_router, prefix=settings.API_PREFIX)
    application.include_router(experiment_router, prefix=settings.API_PREFIX)
    application.include_router(assistant_router, prefix=settings.API_PREFIX)

    # Serve built React SPA from the same origin when frontend/dist exists locally
    frontend_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if frontend_dist.is_dir() and (frontend_dist / "index.html").is_file():
        assets_dir = frontend_dist / "assets"
        if assets_dir.is_dir():
            application.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

        @application.get("/{full_path:path}", include_in_schema=False)
        async def serve_spa(full_path: str):
            if full_path == "api" or full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="Not Found")
            candidate = (frontend_dist / full_path).resolve()
            if full_path and candidate.is_file() and candidate.is_relative_to(frontend_dist.resolve()):
                return FileResponse(str(candidate))
            return FileResponse(str(frontend_dist / "index.html"))

    return application


app = create_app()
