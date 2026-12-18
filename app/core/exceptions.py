"""Application exceptions mapped to HTTP problem responses."""

from typing import Any


class NexoraError(Exception):
    """Base application error."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "nexora_error",
        status_code: int = 400,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}


class NotFoundError(NexoraError):
    def __init__(self, message: str = "Resource not found") -> None:
        super().__init__(message, code="not_found", status_code=404)


class UnauthorizedError(NexoraError):
    def __init__(self, message: str = "Unauthorized") -> None:
        super().__init__(message, code="unauthorized", status_code=401)


class ForbiddenError(NexoraError):
    def __init__(self, message: str = "Forbidden") -> None:
        super().__init__(message, code="forbidden", status_code=403)


class ConflictError(NexoraError):
    def __init__(self, message: str = "Conflict") -> None:
        super().__init__(message, code="conflict", status_code=409)


class ValidationError(NexoraError):
    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message,
            code="validation_error",
            status_code=422,
            details=details,
        )


class ServiceUnavailableError(NexoraError):
    def __init__(self, message: str = "Service temporarily unavailable") -> None:
        super().__init__(message, code="service_unavailable", status_code=503)
