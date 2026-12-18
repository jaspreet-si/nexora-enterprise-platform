"""Notifications and SSE."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated, Any
from uuid import UUID

from app.api.schemas.envelope import ok
from app.dependencies.auth import get_current_user
from app.dependencies.database import get_db_session
from app.modules.auth.application.service import CurrentUser
from app.modules.notifications.application.service import NotificationService
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

router = APIRouter(prefix="/notifications", tags=["notifications"])


class PreferenceUpdate(BaseModel):
    channel: str
    enabled: bool


async def get_notification_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> NotificationService:
    return NotificationService(session)


@router.get("")
async def list_notifications(
    user: Annotated[CurrentUser, Depends(get_current_user)],
    service: Annotated[NotificationService, Depends(get_notification_service)],
) -> dict[str, Any]:
    notes = await service.list_for_user(user.id)
    data = [
        {
            "id": str(n.id),
            "title": n.title,
            "body": n.body,
            "read_at": n.read_at.isoformat() if n.read_at else None,
            "created_at": n.created_at.isoformat(),
        }
        for n in notes
    ]
    return ok(data)


@router.post("/{notification_id}/read")
async def mark_read(
    notification_id: UUID,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    service: Annotated[NotificationService, Depends(get_notification_service)],
) -> dict[str, Any]:
    note = await service.mark_read(user.id, notification_id)
    return ok({"id": str(note.id), "read_at": note.read_at.isoformat() if note.read_at else None})


@router.put("/preferences")
async def update_preferences(
    body: PreferenceUpdate,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    service: Annotated[NotificationService, Depends(get_notification_service)],
) -> dict[str, Any]:
    await service.set_preference(user.id, body.channel, body.enabled)
    return ok({"channel": body.channel, "enabled": body.enabled})


@router.get("/stream")
async def notification_stream(
    user: Annotated[CurrentUser, Depends(get_current_user)],
    service: Annotated[NotificationService, Depends(get_notification_service)],
) -> EventSourceResponse:
    async def generator() -> AsyncIterator[dict[str, str]]:
        async for item in service.stream_events(user.id):
            yield {"event": item["event"], "data": item["data"]}

    return EventSourceResponse(generator())
