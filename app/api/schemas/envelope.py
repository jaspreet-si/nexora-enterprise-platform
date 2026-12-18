"""Standard API response envelope."""

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class ResponseMeta(BaseModel):
    limit: int | None = None
    offset: int | None = None
    total: int | None = None
    next_cursor: str | None = None
    has_more: bool | None = None


class Envelope(BaseModel, Generic[T]):
    data: T
    meta: ResponseMeta = Field(default_factory=ResponseMeta)


def ok(data: T, **meta: Any) -> dict[str, Any]:
    return {"data": data, "meta": ResponseMeta(**meta) if meta else ResponseMeta()}
