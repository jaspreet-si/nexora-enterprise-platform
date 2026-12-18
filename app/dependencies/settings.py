"""Settings dependency."""

from fastapi import Request

from app.core.config import Settings


def get_settings_from_app(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings
