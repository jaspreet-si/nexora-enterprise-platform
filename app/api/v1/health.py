"""Liveness and readiness health checks."""

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies.database import get_db_session
from app.dependencies.redis import get_redis
from app.infrastructure.redis.client import ping_redis

router = APIRouter(tags=["health"])


@router.get("/health/live", status_code=status.HTTP_200_OK)
async def liveness() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/ready")
async def readiness(
    request: Request,
    session: AsyncSession = Depends(get_db_session),  # noqa: B008
) -> JSONResponse:
    checks: dict[str, str] = {}
    ready = True

    try:
        await session.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception:
        checks["database"] = "error"
        ready = False

    redis = get_redis(request)
    try:
        if await ping_redis(redis):
            checks["redis"] = "ok"
        else:
            checks["redis"] = "error"
            ready = False
    except Exception:
        checks["redis"] = "error"
        ready = False

    body = {"status": "ok" if ready else "degraded", "checks": checks}
    code = status.HTTP_200_OK if ready else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(content=body, status_code=code)
