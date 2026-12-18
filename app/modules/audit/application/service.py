"""Append-only audit logging."""

from __future__ import annotations

import uuid
from typing import Any

from app.infrastructure.database.models.audit import AuditLogModel
from sqlalchemy.ext.asyncio import AsyncSession


class AuditService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def record(
        self,
        *,
        action: str,
        resource_type: str,
        resource_id: str | None = None,
        organization_id: uuid.UUID | None = None,
        actor_user_id: uuid.UUID | None = None,
        metadata: dict[str, Any] | None = None,
        ip_hash: str | None = None,
    ) -> None:
        self._session.add(
            AuditLogModel(
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                organization_id=organization_id,
                actor_user_id=actor_user_id,
                metadata_=metadata,
                ip_hash=ip_hash,
            )
        )
