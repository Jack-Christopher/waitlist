from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import JoinAttempt
from app.seed import utcnow


class ThrottledError(Exception):
    pass


def assert_device_allowed(
    db: Session,
    restaurant_id: int,
    device_id: str,
    max_per_hour: int,
) -> None:
    cutoff = utcnow() - timedelta(hours=1)
    count = db.scalar(
        select(func.count(JoinAttempt.id)).where(
            JoinAttempt.restaurant_id == restaurant_id,
            JoinAttempt.device_id == device_id,
            JoinAttempt.created_at >= cutoff,
        )
    )
    if (count or 0) >= max_per_hour:
        raise ThrottledError()


def assert_ip_allowed(
    db: Session,
    restaurant_id: int,
    ip: str | None,
    max_per_hour: int,
) -> None:
    if not ip:
        return
    cutoff = utcnow() - timedelta(hours=1)
    count = db.scalar(
        select(func.count(JoinAttempt.id)).where(
            JoinAttempt.restaurant_id == restaurant_id,
            JoinAttempt.ip == ip,
            JoinAttempt.created_at >= cutoff,
        )
    )
    if (count or 0) >= max_per_hour:
        raise ThrottledError()


def record_join_attempt(
    db: Session,
    restaurant_id: int,
    device_id: str,
    ip: str | None,
) -> None:
    db.add(
        JoinAttempt(
            restaurant_id=restaurant_id,
            device_id=device_id,
            ip=ip,
            created_at=utcnow(),
        )
    )
