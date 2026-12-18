"""Comments and attachments."""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from app.api.schemas.envelope import ok
from app.core.config import Settings
from app.dependencies.auth import get_current_user
from app.dependencies.authorization import require_header_org_membership
from app.dependencies.container import get_settings
from app.dependencies.database import get_db_session
from app.modules.auth.application.service import CurrentUser
from app.modules.collaboration.application.service import CollaborationService
from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(tags=["collaboration"])


class CommentCreate(BaseModel):
    entity_type: str = Field(default="task", max_length=50)
    entity_id: UUID
    body: str = Field(min_length=1)


class AttachmentCreate(BaseModel):
    entity_type: str = Field(default="task", max_length=50)
    entity_id: UUID
    filename: str
    content_type: str
    size_bytes: int = Field(ge=0, le=50_000_000)


async def get_collaboration_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> CollaborationService:
    return CollaborationService(session, settings)


@router.post("/comments", status_code=status.HTTP_201_CREATED)
async def create_comment(
    body: CommentCreate,
    org_id: Annotated[UUID, Depends(require_header_org_membership)],
    user: Annotated[CurrentUser, Depends(get_current_user)],
    service: Annotated[CollaborationService, Depends(get_collaboration_service)],
) -> dict[str, Any]:
    comment = await service.add_comment(
        user.id,
        org_id,
        entity_type=body.entity_type,
        entity_id=body.entity_id,
        body=body.body,
    )
    return ok(
        {
            "id": str(comment.id),
            "body": comment.body,
            "author_user_id": str(comment.author_user_id),
        }
    )


@router.get("/comments")
async def list_comments(
    entity_type: str,
    entity_id: UUID,
    org_id: Annotated[UUID, Depends(require_header_org_membership)],
    service: Annotated[CollaborationService, Depends(get_collaboration_service)],
) -> dict[str, Any]:
    comments = await service.list_comments(org_id, entity_type, entity_id)
    data = [
        {
            "id": str(c.id),
            "body": c.body,
            "author_user_id": str(c.author_user_id),
            "created_at": c.created_at.isoformat(),
        }
        for c in comments
    ]
    return ok(data)


@router.post("/attachments/presign", status_code=status.HTTP_201_CREATED)
async def presign_attachment(
    body: AttachmentCreate,
    org_id: Annotated[UUID, Depends(require_header_org_membership)],
    user: Annotated[CurrentUser, Depends(get_current_user)],
    service: Annotated[CollaborationService, Depends(get_collaboration_service)],
) -> dict[str, Any]:
    result = await service.create_attachment_upload(
        user.id,
        org_id,
        entity_type=body.entity_type,
        entity_id=body.entity_id,
        filename=body.filename,
        content_type=body.content_type,
        size_bytes=body.size_bytes,
    )
    return ok(result)
