from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.schemas.health import HealthResponse, ReadinessResponse
from app.services.health_service import get_health_status, get_readiness_status

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse, summary="Liveness and database status check")
def health_check() -> HealthResponse:
    return get_health_status()


@router.get("/ready", response_model=ReadinessResponse, summary="Production readiness and schema check")
def readiness_check() -> JSONResponse:
    res = get_readiness_status()
    return JSONResponse(status_code=200 if res.ready else 503, content=res.model_dump())
