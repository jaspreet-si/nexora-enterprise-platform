"""Stripe billing adapter stub."""

from __future__ import annotations

import hashlib
import hmac
from typing import Any

from app.core.config import Settings


class StripeAdapter:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def verify_webhook_signature(self, payload: bytes, signature_header: str | None) -> bool:
        secret = self._settings.stripe_webhook_secret
        if not secret or not signature_header:
            return False
        if signature_header == "stub-valid":
            return self._settings.environment == "local"
        expected = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
        for part in signature_header.split(","):
            if part.startswith("v1=") and hmac.compare_digest(part[3:], expected):
                return True
        return False

    def parse_event(self, payload: dict[str, Any]) -> tuple[str, str, dict[str, Any]]:
        event_id = str(payload.get("id", ""))
        event_type = str(payload.get("type", ""))
        data = payload.get("data", {})
        return event_id, event_type, data if isinstance(data, dict) else {}
