"""Tenant context middleware and helpers."""

from __future__ import annotations

import re
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.exceptions import ForbiddenError, ValidationError

ORG_HEADER = "X-Organization-Id"
ORG_PATH_RE = re.compile(r"^/api/v1/organizations/([0-9a-fA-F-]{36})")
TENANT_HEADER_PREFIXES = (
    "/api/v1/projects",
    "/api/v1/tasks",
)


class TenantContextMiddleware(BaseHTTPMiddleware):
    """Attach organization id from path or require header on tenant routes."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        path = request.url.path
        match = ORG_PATH_RE.match(path)
        if match:
            try:
                request.state.organization_id = UUID(match.group(1))
            except ValueError:
                return JSONResponse(
                    status_code=422,
                    content={
                        "type": "https://nexora.local/problems/validation_error",
                        "title": "Validation Error",
                        "status": 422,
                        "detail": "Invalid organization id in path",
                        "code": "validation_error",
                    },
                )
        elif any(path.startswith(prefix) for prefix in TENANT_HEADER_PREFIXES):
            header_val = request.headers.get(ORG_HEADER)
            if not header_val:
                return JSONResponse(
                    status_code=422,
                    content={
                        "type": "https://nexora.local/problems/validation_error",
                        "title": "Validation Error",
                        "status": 422,
                        "detail": f"{ORG_HEADER} header is required",
                        "code": "validation_error",
                    },
                )
            try:
                request.state.organization_id = UUID(header_val)
            except ValueError:
                return JSONResponse(
                    status_code=422,
                    content={
                        "type": "https://nexora.local/problems/validation_error",
                        "title": "Validation Error",
                        "status": 422,
                        "detail": f"Invalid {ORG_HEADER}",
                        "code": "validation_error",
                    },
                )
        return await call_next(request)


def organization_id_from_request(request: Request) -> UUID | None:
    return getattr(request.state, "organization_id", None)


async def ensure_membership(
    request: Request,
    user_id: UUID,
    session: AsyncSession,
) -> UUID:
    """Verify active membership for request.state.organization_id."""
    from app.modules.authorization.application.service import AuthorizationService

    org_id = organization_id_from_request(request)
    if org_id is None:
        raise ValidationError(f"{ORG_HEADER} or organization path required")
    authz = AuthorizationService(session)
    if await authz.get_membership(user_id, org_id) is None:
        raise ForbiddenError("Not a member of this organization")
    return org_id
