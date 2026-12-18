"""In-app notifications and preferences."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

from app.infrastructure.database.models.notification import (
    NotificationModel,
    NotificationPreferenceModel,
)
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession


class NotificationService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        user_id: uuid.UUID,
        title: str,
        body: str,
        *,
        organization_id: uuid.UUID | None = None,
        channel: str = "in_app",
        payload: dict[str, Any] | None = None,
    ) -> NotificationModel:
        pref = await self._session.scalar(
            select(NotificationPreferenceModel).where(
                NotificationPreferenceModel.user_id == user_id,
                NotificationPreferenceModel.channel == channel,
            )
        )
        if pref is not None and not pref.enabled:
            raise ValueError("notifications disabled for channel")
        note = NotificationModel(
            user_id=user_id,
            organization_id=organization_id,
            channel=channel,
            title=title,
            body=body,
            payload=payload,
        )
        self._session.add(note)
        await self._session.commit()
        await self._session.refresh(note)
        return note

    async def list_for_user(self, user_id: uuid.UUID, limit: int = 50) -> list[NotificationModel]:
        rows = await self._session.scalars(
            select(NotificationModel)
            .where(NotificationModel.user_id == user_id)
            .order_by(desc(NotificationModel.created_at))
            .limit(limit)
        )
        return list(rows.all())

    async def mark_read(self, user_id: uuid.UUID, notification_id: uuid.UUID) -> NotificationModel:
        note = await self._session.get(NotificationModel, notification_id)
        if note is None or note.user_id != user_id:
            from app.core.exceptions import NotFoundError

            raise NotFoundError("Notification not found")
        note.read_at = datetime.now(UTC)
        await self._session.commit()
        await self._session.refresh(note)
        return note

    async def set_preference(self, user_id: uuid.UUID, channel: str, enabled: bool) -> None:
        pref = await self._session.scalar(
            select(NotificationPreferenceModel).where(
                NotificationPreferenceModel.user_id == user_id,
                NotificationPreferenceModel.channel == channel,
            )
        )
        if pref is None:
            pref = NotificationPreferenceModel(user_id=user_id, channel=channel, enabled=enabled)
            self._session.add(pref)
        else:
            pref.enabled = enabled
        await self._session.commit()

    async def stream_events(self, user_id: uuid.UUID) -> AsyncIterator[dict[str, str]]:
        """Simple heartbeat SSE stream (production would use pub/sub)."""
        for _ in range(3):
            yield {"event": "heartbeat", "data": datetime.now(UTC).isoformat()}
            await asyncio.sleep(0.01)
        note = await self.create(user_id, "Welcome", "Notifications stream connected")
        yield {
            "event": "notification",
            "data": f'{{"id":"{note.id}","title":"{note.title}"}}',
        }
