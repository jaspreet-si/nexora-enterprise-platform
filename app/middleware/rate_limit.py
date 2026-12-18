"""Redis-backed sliding-window rate limiting."""

from __future__ import annotations

import time

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.config import Settings

AUTH_PATHS = (
    "/auth/login",
    "/auth/register",
    "/auth/forgot-password",
    "/auth/resend-verification",
)


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, settings: Settings) -> None:  # type: ignore[no-untyped-def]
        super().__init__(app)
        self._settings = settings

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if not self._settings.rate_limit_enabled:
            return await call_next(request)

        path_suffix = request.url.path
        api_prefix = self._settings.api_prefix
        if path_suffix.startswith(api_prefix):
            path_suffix = path_suffix[len(api_prefix) :]

        limit = self._settings.rate_limit_default_per_minute
        for auth_path in AUTH_PATHS:
            if path_suffix.startswith(auth_path):
                limit = self._settings.rate_limit_login_per_minute
                break

        client_ip = request.client.host if request.client else "unknown"
        bucket = (
            f"nexora:ratelimit:{client_ip}:{path_suffix.split('/')[1] if path_suffix else 'root'}"
        )
        window = 60
        now = int(time.time())

        redis = getattr(request.app.state, "redis", None)
        if redis is None:
            return await call_next(request)

        try:
            pipe = redis.pipeline()
            pipe.zremrangebyscore(bucket, 0, now - window)
            pipe.zadd(bucket, {str(now): now})
            pipe.zcard(bucket)
            pipe.expire(bucket, window + 1)
            results = await pipe.execute()
            count = int(results[2])
            if count > limit:
                return JSONResponse(
                    status_code=429,
                    content={
                        "type": "https://nexora.local/problems/rate_limited",
                        "title": "Too Many Requests",
                        "status": 429,
                        "detail": "Rate limit exceeded. Retry later.",
                    },
                    headers={"Retry-After": "60"},
                )
        except Exception:
            return await call_next(request)

        return await call_next(request)
