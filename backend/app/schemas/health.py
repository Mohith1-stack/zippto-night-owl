from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel


class HealthResponse(BaseModel):
    application_status: str
    status: str
    service: str
    version: str
    environment: str
    schema_version: str
    database_status: str
    database: str
    database_detail: Optional[str] = None
    analytics_source: str = "unavailable"
    timestamp_utc: str

    @classmethod
    def build(
        cls,
        service: str,
        version: str,
        environment: str,
        db_status: str,
        db_detail: Optional[str],
        analytics_source: Optional[str] = None,
        schema_version: str = "2026.12.phase9",
    ) -> "HealthResponse":
        src = analytics_source or ("postgresql" if db_status == "connected" else "unavailable")
        app_status = "ok" if db_status == "connected" else "degraded"
        return cls(
            application_status=app_status,
            status=app_status,
            service=service,
            version=version,
            environment=environment,
            schema_version=schema_version,
            database_status=db_status,
            database=db_status,
            database_detail=db_detail,
            analytics_source=src,
            timestamp_utc=datetime.now(timezone.utc).isoformat(),
        )


class ReadinessResponse(BaseModel):
    ready: bool
    application_status: str
    database_status: str
    analytics_source: str
    environment: str
    schema_version: str
    schema_ready: bool
    detail: str
    timestamp_utc: str
