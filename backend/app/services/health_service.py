from datetime import datetime, timezone
from app.core.config import settings
from app.core.database import (
    check_database_connection,
    check_schema_readiness,
    get_analytics_source,
)
from app.schemas.health import HealthResponse, ReadinessResponse


def get_health_status() -> HealthResponse:
    db_status, db_detail = check_database_connection()
    analytics_source = get_analytics_source(db_status)
    return HealthResponse.build(
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.active_environment,
        db_status=db_status,
        db_detail=db_detail,
        analytics_source=analytics_source,
        schema_version=settings.SCHEMA_VERSION,
    )


def get_readiness_status() -> ReadinessResponse:
    db_status, db_detail = check_database_connection()
    analytics_source = get_analytics_source(db_status)
    schema_ready, schema_detail = check_schema_readiness(db_status)

    if settings.is_production:
        ready = db_status == "connected" and schema_ready and analytics_source == "postgresql"
    else:
        ready = schema_ready and analytics_source in {"postgresql", "local_sqlite_test_db"}

    detail = schema_detail if db_status == "connected" or schema_ready else (db_detail or schema_detail)
    return ReadinessResponse(
        ready=ready,
        application_status="ready" if ready else "not_ready",
        database_status=db_status,
        analytics_source=analytics_source,
        environment=settings.active_environment,
        schema_version=settings.SCHEMA_VERSION,
        schema_ready=schema_ready,
        detail=detail,
        timestamp_utc=datetime.now(timezone.utc).isoformat(),
    )
