"""Authentication HTTP routes."""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from app.api.schemas.envelope import ok
from app.api.v1.auth.schemas import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    ResendVerificationRequest,
    ResetPasswordRequest,
    SessionResponse,
    TokenResponse,
    UserResponse,
    VerifyEmailRequest,
)
from app.core.config import Settings
from app.dependencies.auth import (
    client_ip,
    get_auth_service,
    get_current_user,
    user_agent,
)
from app.dependencies.container import get_settings
from app.modules.auth.application.service import AuthService, AuthTokens, CurrentUser
from fastapi import APIRouter, Depends, Request, Response, status

router = APIRouter(prefix="/auth", tags=["auth"])


def _token_response(tokens: AuthTokens, settings: Settings) -> TokenResponse:
    return TokenResponse(
        access_token=tokens.access_token,
        expires_in=tokens.expires_in,
        refresh_token=tokens.refresh_token,
    )


def _set_refresh_cookie(response: Response, settings: Settings, refresh_token: str) -> None:
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=refresh_token,
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite=settings.refresh_cookie_samesite,
        max_age=settings.refresh_token_ttl_days * 86400,
    )


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    body: RegisterRequest,
    auth: Annotated[AuthService, Depends(get_auth_service)],
) -> dict[str, Any]:
    user_id = await auth.register(
        email=body.email.lower(),
        password=body.password,
        display_name=body.display_name,
    )
    return ok({"user_id": str(user_id)})


@router.post("/verify-email")
async def verify_email(
    body: VerifyEmailRequest,
    auth: Annotated[AuthService, Depends(get_auth_service)],
) -> dict[str, Any]:
    await auth.verify_email(body.token)
    return ok({"verified": True})


@router.post("/resend-verification", status_code=status.HTTP_202_ACCEPTED)
async def resend_verification(
    body: ResendVerificationRequest,
    auth: Annotated[AuthService, Depends(get_auth_service)],
) -> dict[str, Any]:
    await auth.resend_verification(body.email.lower())
    return ok({"accepted": True})


@router.post("/login")
async def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    auth: Annotated[AuthService, Depends(get_auth_service)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict[str, Any]:
    tokens = await auth.login(
        email=body.email.lower(),
        password=body.password,
        user_agent=user_agent(request),
        ip=client_ip(request),
        device_label=body.device_label,
    )
    _set_refresh_cookie(response, settings, tokens.refresh_token)
    return ok(_token_response(tokens, settings).model_dump())


@router.post("/refresh")
async def refresh(
    request: Request,
    response: Response,
    auth: Annotated[AuthService, Depends(get_auth_service)],
    settings: Annotated[Settings, Depends(get_settings)],
    body: RefreshRequest | None = None,
) -> dict[str, Any]:
    raw = (body.refresh_token if body else None) or request.cookies.get(
        settings.refresh_cookie_name
    )
    if not raw:
        from app.core.exceptions import UnauthorizedError

        raise UnauthorizedError("Refresh token required")
    tokens = await auth.refresh(raw)
    _set_refresh_cookie(response, settings, tokens.refresh_token)
    return ok(_token_response(tokens, settings).model_dump())


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    user: Annotated[CurrentUser, Depends(get_current_user)],
    auth: Annotated[AuthService, Depends(get_auth_service)],
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
) -> Response:
    await auth.logout(user.session_id)
    response.delete_cookie(settings.refresh_cookie_name)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/logout-all", status_code=status.HTTP_204_NO_CONTENT)
async def logout_all(
    user: Annotated[CurrentUser, Depends(get_current_user)],
    auth: Annotated[AuthService, Depends(get_auth_service)],
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
) -> Response:
    await auth.logout_all(user.id)
    response.delete_cookie(settings.refresh_cookie_name)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
async def forgot_password(
    body: ForgotPasswordRequest,
    auth: Annotated[AuthService, Depends(get_auth_service)],
) -> dict[str, Any]:
    await auth.forgot_password(body.email.lower())
    return ok({"accepted": True})


@router.post("/reset-password")
async def reset_password(
    body: ResetPasswordRequest,
    auth: Annotated[AuthService, Depends(get_auth_service)],
) -> dict[str, Any]:
    await auth.reset_password(body.token, body.new_password)
    return ok({"reset": True})


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(
    body: ChangePasswordRequest,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    auth: Annotated[AuthService, Depends(get_auth_service)],
) -> Response:
    await auth.change_password(user.id, body.current_password, body.new_password)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me")
async def auth_me(user: Annotated[CurrentUser, Depends(get_current_user)]) -> dict[str, Any]:
    return ok(
        UserResponse(
            id=user.id,
            email=user.email,
            display_name=user.display_name,
            email_verified=user.email_verified,
        ).model_dump(mode="json")
    )


@router.get("/sessions")
async def list_sessions(
    user: Annotated[CurrentUser, Depends(get_current_user)],
    auth: Annotated[AuthService, Depends(get_auth_service)],
) -> dict[str, Any]:
    sessions = await auth.list_sessions(user.id)
    data = [
        SessionResponse(
            id=s.id,
            device_label=s.device_label,
            user_agent=s.user_agent,
            created_at=s.created_at.isoformat(),
            last_activity_at=s.last_activity_at.isoformat(),
            expires_at=s.expires_at.isoformat(),
            is_current=s.id == user.session_id,
        ).model_dump(mode="json")
        for s in sessions
    ]
    return ok(data)


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_session(
    session_id: UUID,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    auth: Annotated[AuthService, Depends(get_auth_service)],
) -> Response:
    await auth.revoke_session(user.id, session_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
