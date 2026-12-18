"""Comments and attachments."""

from __future__ import annotations

import uuid

from app.core.config import Settings
from app.core.exceptions import ForbiddenError, NotFoundError
from app.infrastructure.database.models.collaboration import AttachmentModel, CommentModel
from app.infrastructure.storage.s3 import S3StorageAdapter
from app.modules.authorization.application.service import AuthorizationService
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


class CollaborationService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._authz = AuthorizationService(session)
        self._storage = S3StorageAdapter(settings)

    async def add_comment(
        self,
        user_id: uuid.UUID,
        org_id: uuid.UUID,
        *,
        entity_type: str,
        entity_id: uuid.UUID,
        body: str,
    ) -> CommentModel:
        if not await self._authz.user_has_permission(user_id, org_id, "task.write"):
            raise ForbiddenError()
        comment = CommentModel(
            organization_id=org_id,
            author_user_id=user_id,
            entity_type=entity_type,
            entity_id=entity_id,
            body=body,
        )
        self._session.add(comment)
        await self._session.commit()
        await self._session.refresh(comment)
        return comment

    async def list_comments(
        self, org_id: uuid.UUID, entity_type: str, entity_id: uuid.UUID
    ) -> list[CommentModel]:
        rows = await self._session.scalars(
            select(CommentModel).where(
                CommentModel.organization_id == org_id,
                CommentModel.entity_type == entity_type,
                CommentModel.entity_id == entity_id,
                CommentModel.deleted_at.is_(None),
            )
        )
        return list(rows.all())

    async def create_attachment_upload(
        self,
        user_id: uuid.UUID,
        org_id: uuid.UUID,
        *,
        entity_type: str,
        entity_id: uuid.UUID,
        filename: str,
        content_type: str,
        size_bytes: int,
    ) -> dict[str, object]:
        if not await self._authz.user_has_permission(user_id, org_id, "task.write"):
            raise ForbiddenError()
        key = self._storage.generate_storage_key(org_id, filename, entity_type, entity_id)
        presigned = self._storage.presigned_put(key, content_type)
        attachment = AttachmentModel(
            organization_id=org_id,
            uploaded_by_user_id=user_id,
            entity_type=entity_type,
            entity_id=entity_id,
            filename=filename,
            content_type=content_type,
            size_bytes=size_bytes,
            storage_key=key,
        )
        self._session.add(attachment)
        await self._session.commit()
        await self._session.refresh(attachment)
        return {
            "attachment_id": str(attachment.id),
            "upload_url": presigned.upload_url,
            "storage_key": presigned.storage_key,
            "expires_in": presigned.expires_in,
        }

    async def get_attachment(self, org_id: uuid.UUID, attachment_id: uuid.UUID) -> AttachmentModel:
        att = await self._session.get(AttachmentModel, attachment_id)
        if att is None or att.organization_id != org_id:
            raise NotFoundError("Attachment not found")
        return att
