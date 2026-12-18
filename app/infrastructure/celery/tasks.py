"""Celery tasks."""

from __future__ import annotations

import asyncio
import smtplib
from email.message import EmailMessage

from sqlalchemy import select

from app.core.config import get_settings
from app.infrastructure.celery.app import celery_app
from app.infrastructure.database.celery_session import celery_db_session
from app.infrastructure.database.models.outbox import OutboxMessageModel


def _send_smtp(to: str, subject: str, body: str) -> None:
    settings = get_settings()
    msg = EmailMessage()
    msg["From"] = settings.smtp_from
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as smtp:
        if settings.smtp_user:
            smtp.login(settings.smtp_user, settings.smtp_password)
        smtp.send_message(msg)


async def _process_outbox_batch() -> int:
    settings = get_settings()
    processed = 0
    async with celery_db_session(settings) as session:
        rows = (
            await session.scalars(
                select(OutboxMessageModel)
                .where(OutboxMessageModel.published_at.is_(None))
                .order_by(OutboxMessageModel.created_at)
                .limit(50)
            )
        ).all()
        for row in rows:
            if row.event_type == "email.send":
                payload = row.payload
                _send_smtp(
                    str(payload["to"]),
                    str(payload["subject"]),
                    str(payload["body"]),
                )
            from datetime import UTC, datetime

            row.published_at = datetime.now(UTC)
            processed += 1
        await session.commit()
    return processed


@celery_app.task(name="nexora.process_outbox")
def process_outbox() -> int:
    return asyncio.run(_process_outbox_batch())


@celery_app.task(
    name="nexora.send_email",
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=5,
)
def send_email(to: str, subject: str, body: str) -> None:
    _send_smtp(to, subject, body)
