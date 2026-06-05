import logging
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


async def audit_log(
    db: AsyncSession,
    *,
    user_id: str,
    event_kind: str,
    payload: dict[str, Any] | None = None,
) -> None:
    from app.admin.models import AuditLog

    entry = AuditLog(
        user_id=user_id,
        event_kind=event_kind,
        payload=payload or {},
        occurred_at=datetime.now(UTC),
    )
    db.add(entry)
    logger.info("audit: user_id=%s event_kind=%s", user_id, event_kind)
