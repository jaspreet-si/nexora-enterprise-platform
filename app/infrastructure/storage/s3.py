"""S3 storage adapter stub with presigned URL pattern."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.core.config import Settings


@dataclass(frozen=True)
class PresignedUpload:
    upload_url: str
    storage_key: str
    expires_in: int


class S3StorageAdapter:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def generate_storage_key(
        self, organization_id: uuid.UUID, filename: str, entity_type: str, entity_id: uuid.UUID
    ) -> str:
        safe_name = filename.replace("/", "_").replace("\\", "_")[:200]
        return f"orgs/{organization_id}/{entity_type}/{entity_id}/{uuid.uuid4()}-{safe_name}"

    def presigned_put(
        self, storage_key: str, content_type: str, expires_in: int = 3600
    ) -> PresignedUpload:
        base = self._settings.s3_endpoint_url.rstrip("/")
        bucket = self._settings.s3_bucket
        url = (
            f"{base}/{bucket}/{storage_key}?X-Amz-Expires={expires_in}&content-type={content_type}"
        )
        return PresignedUpload(upload_url=url, storage_key=storage_key, expires_in=expires_in)

    def presigned_get(self, storage_key: str, expires_in: int = 3600) -> str:
        base = self._settings.s3_endpoint_url.rstrip("/")
        bucket = self._settings.s3_bucket
        return f"{base}/{bucket}/{storage_key}?X-Amz-Expires={expires_in}&method=GET"
