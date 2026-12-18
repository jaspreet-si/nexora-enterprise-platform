"""Authentication and session application service."""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from app.core.config import Settings
from app.core.exceptions import (
    ConflictError,
    ForbiddenError,
    NexoraError,
    UnauthorizedError,
    ValidationError,
)
from app.core.jwt_tokens import create_access_token, decode_access_token
from app.core.security import hash_password, verify_password
from app.core.tokens import generate_opaque_token, hash_token
from app.infrastructure.database.models.outbox import OutboxMessageModel
from app.infrastructure.database.models.user import (
    EmailVerificationTokenModel,
    PasswordResetTokenModel,
    RefreshTokenModel,
    UserModel,
    UserSessionModel,
)
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession


@dataclass(frozen=True)
class AuthTokens:
    access_token: str
    expires_in: int
    refresh_token: str
    session_id: uuid.UUID


@dataclass(frozen=True)
class CurrentUser:
    id: uuid.UUID
    email: str
    session_id: uuid.UUID
    display_name: str
    email_verified: bool


class AuthService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings

    def _ip_hash(self, ip: str | None) -> str | None:
        if not ip:
            return None
        salted = f"{self._settings.ip_hash_salt}:{ip}"
        return hashlib.sha256(salted.encode()).hexdigest()

    async def _enqueue_email(self, to: str, subject: str, body: str) -> None:
        self._session.add(
            OutboxMessageModel(
                event_type="email.send",
                aggregate_type="email",
                payload={"to": to, "subject": subject, "body": body},
            )
        )

    async def register(
        self,
        *,
        email: str,
        password: str,
        display_name: str,
    ) -> uuid.UUID:
        existing = await self._session.scalar(select(UserModel).where(UserModel.email == email))
        if existing:
            raise ConflictError("Email already registered")
        user = UserModel(
            email=email,
            password_hash=hash_password(password, self._settings),
            display_name=display_name or email.split("@")[0],
        )
        self._session.add(user)
        await self._session.flush()
        token = generate_opaque_token()
        self._session.add(
            EmailVerificationTokenModel(
                user_id=user.id,
                token_hash=hash_token(token),
                expires_at=datetime.now(UTC) + timedelta(hours=24),
            )
        )
        await self._enqueue_email(
            email,
            "Verify your Nexora account",
            f"Your verification token: {token}",
        )
        await self._session.commit()
        return user.id

    async def verify_email(self, token: str) -> None:
        token_hash = hash_token(token)
        row = await self._session.scalar(
            select(EmailVerificationTokenModel).where(
                EmailVerificationTokenModel.token_hash == token_hash,
                EmailVerificationTokenModel.used_at.is_(None),
            )
        )
        if row is None or row.expires_at < datetime.now(UTC):
            raise ValidationError("Invalid or expired verification token")
        user = await self._session.get(UserModel, row.user_id)
        if user is None:
            raise ValidationError("Invalid verification token")
        user.email_verified_at = datetime.now(UTC)
        row.used_at = datetime.now(UTC)
        await self._session.commit()

    async def resend_verification(self, email: str) -> None:
        user = await self._session.scalar(select(UserModel).where(UserModel.email == email))
        if user is None or user.email_verified_at is not None:
            return
        token = generate_opaque_token()
        self._session.add(
            EmailVerificationTokenModel(
                user_id=user.id,
                token_hash=hash_token(token),
                expires_at=datetime.now(UTC) + timedelta(hours=24),
            )
        )
        await self._enqueue_email(
            email, "Verify your Nexora account", f"Your verification token: {token}"
        )
        await self._session.commit()

    async def login(
        self,
        *,
        email: str,
        password: str,
        user_agent: str | None,
        ip: str | None,
        device_label: str | None = None,
    ) -> AuthTokens:
        user = await self._session.scalar(select(UserModel).where(UserModel.email == email))
        if user is None or not user.password_hash:
            raise UnauthorizedError("Invalid credentials")
        if user.locked_until and user.locked_until > datetime.now(UTC):
            raise NexoraError("Account temporarily locked", code="account_locked", status_code=423)
        if not verify_password(password, user.password_hash, self._settings):
            user.failed_login_count += 1
            if user.failed_login_count >= self._settings.account_lockout_threshold:
                user.locked_until = datetime.now(UTC) + timedelta(
                    minutes=self._settings.account_lockout_minutes
                )
            await self._session.commit()
            raise UnauthorizedError("Invalid credentials")
        if not user.is_active:
            raise ForbiddenError("Account deactivated")
        user.failed_login_count = 0
        user.locked_until = None
        return await self._issue_tokens(
            user, user_agent=user_agent, ip=ip, device_label=device_label
        )

    async def _issue_tokens(
        self,
        user: UserModel,
        *,
        user_agent: str | None,
        ip: str | None,
        device_label: str | None,
    ) -> AuthTokens:
        session = UserSessionModel(
            user_id=user.id,
            expires_at=datetime.now(UTC) + timedelta(days=self._settings.refresh_token_ttl_days),
            ip_hash=self._ip_hash(ip),
            user_agent=(user_agent or "")[:512] or None,
            device_label=device_label,
        )
        self._session.add(session)
        await self._session.flush()
        refresh = generate_opaque_token()
        family_id = uuid.uuid4()
        self._session.add(
            RefreshTokenModel(
                session_id=session.id,
                token_hash=hash_token(refresh),
                family_id=family_id,
                expires_at=session.expires_at,
            )
        )
        access, expires_in = create_access_token(
            self._settings, user_id=user.id, session_id=session.id
        )
        await self._session.commit()
        return AuthTokens(
            access_token=access,
            expires_in=expires_in,
            refresh_token=refresh,
            session_id=session.id,
        )

    async def refresh(self, refresh_token: str) -> AuthTokens:
        token_hash = hash_token(refresh_token)
        row = await self._session.scalar(
            select(RefreshTokenModel).where(RefreshTokenModel.token_hash == token_hash)
        )
        if row is None:
            raise UnauthorizedError("Invalid refresh token")
        if row.revoked and row.replaced_by_id is not None:
            await self._revoke_family(row.family_id)
            raise UnauthorizedError("Refresh token reuse detected")
        if row.revoked or row.expires_at < datetime.now(UTC):
            raise UnauthorizedError("Invalid refresh token")
        session = await self._session.get(UserSessionModel, row.session_id)
        if session is None or session.revoked_at is not None:
            raise UnauthorizedError("Session revoked")
        user = await self._session.get(UserModel, session.user_id)
        if user is None or not user.is_active:
            raise UnauthorizedError("User inactive")
        row.revoked = True
        new_refresh = generate_opaque_token()
        new_row = RefreshTokenModel(
            session_id=session.id,
            token_hash=hash_token(new_refresh),
            family_id=row.family_id,
            expires_at=row.expires_at,
        )
        self._session.add(new_row)
        await self._session.flush()
        row.replaced_by_id = new_row.id
        session.last_activity_at = datetime.now(UTC)
        access, expires_in = create_access_token(
            self._settings, user_id=user.id, session_id=session.id
        )
        await self._session.commit()
        return AuthTokens(
            access_token=access,
            expires_in=expires_in,
            refresh_token=new_refresh,
            session_id=session.id,
        )

    async def _revoke_family(self, family_id: uuid.UUID) -> None:
        await self._session.execute(
            update(RefreshTokenModel)
            .where(RefreshTokenModel.family_id == family_id)
            .values(revoked=True)
        )
        tokens = (
            await self._session.scalars(
                select(RefreshTokenModel).where(RefreshTokenModel.family_id == family_id)
            )
        ).all()
        session_ids = {t.session_id for t in tokens}
        now = datetime.now(UTC)
        for sid in session_ids:
            session = await self._session.get(UserSessionModel, sid)
            if session and session.revoked_at is None:
                session.revoked_at = now
        await self._session.commit()

    async def logout(self, session_id: uuid.UUID) -> None:
        session = await self._session.get(UserSessionModel, session_id)
        if session:
            session.revoked_at = datetime.now(UTC)
            await self._session.execute(
                update(RefreshTokenModel)
                .where(RefreshTokenModel.session_id == session_id)
                .values(revoked=True)
            )
            await self._session.commit()

    async def logout_all(self, user_id: uuid.UUID) -> None:
        now = datetime.now(UTC)
        sessions = (
            await self._session.scalars(
                select(UserSessionModel).where(
                    UserSessionModel.user_id == user_id,
                    UserSessionModel.revoked_at.is_(None),
                )
            )
        ).all()
        for session in sessions:
            session.revoked_at = now
            await self._session.execute(
                update(RefreshTokenModel)
                .where(RefreshTokenModel.session_id == session.id)
                .values(revoked=True)
            )
        await self._session.commit()

    async def forgot_password(self, email: str) -> None:
        user = await self._session.scalar(select(UserModel).where(UserModel.email == email))
        if user is None:
            return
        token = generate_opaque_token()
        self._session.add(
            PasswordResetTokenModel(
                user_id=user.id,
                token_hash=hash_token(token),
                expires_at=datetime.now(UTC) + timedelta(hours=1),
            )
        )
        await self._enqueue_email(email, "Password reset", f"Reset token: {token}")
        await self._session.commit()

    async def reset_password(self, token: str, new_password: str) -> None:
        row = await self._session.scalar(
            select(PasswordResetTokenModel).where(
                PasswordResetTokenModel.token_hash == hash_token(token),
                PasswordResetTokenModel.used_at.is_(None),
            )
        )
        if row is None or row.expires_at < datetime.now(UTC):
            raise ValidationError("Invalid or expired reset token")
        user = await self._session.get(UserModel, row.user_id)
        if user is None:
            raise ValidationError("Invalid reset token")
        user.password_hash = hash_password(new_password, self._settings)
        row.used_at = datetime.now(UTC)
        await self.logout_all(user.id)
        await self._session.commit()

    async def change_password(self, user_id: uuid.UUID, current: str, new_password: str) -> None:
        user = await self._session.get(UserModel, user_id)
        if user is None or not user.password_hash:
            raise UnauthorizedError()
        if not verify_password(current, user.password_hash, self._settings):
            raise UnauthorizedError("Current password is incorrect")
        user.password_hash = hash_password(new_password, self._settings)
        await self._session.commit()

    async def get_current_user_from_token(self, access_token: str) -> CurrentUser:
        payload = decode_access_token(self._settings, access_token)
        user_id = uuid.UUID(payload["sub"])
        session_id = uuid.UUID(payload["sid"])
        user = await self._session.get(UserModel, user_id)
        if user is None or not user.is_active:
            raise UnauthorizedError()
        if self._settings.strict_session_check:
            session = await self._session.get(UserSessionModel, session_id)
            if session is None or session.revoked_at or session.expires_at < datetime.now(UTC):
                raise UnauthorizedError("Session invalid")
        return CurrentUser(
            id=user.id,
            email=user.email,
            session_id=session_id,
            display_name=user.display_name,
            email_verified=user.email_verified_at is not None,
        )

    async def list_sessions(self, user_id: uuid.UUID) -> list[UserSessionModel]:
        return list(
            await self._session.scalars(
                select(UserSessionModel).where(
                    UserSessionModel.user_id == user_id,
                    UserSessionModel.revoked_at.is_(None),
                    UserSessionModel.expires_at > datetime.now(UTC),
                )
            )
        )

    async def revoke_session(self, user_id: uuid.UUID, session_id: uuid.UUID) -> None:
        session = await self._session.get(UserSessionModel, session_id)
        if session is None or session.user_id != user_id:
            raise ForbiddenError()
        await self.logout(session_id)
