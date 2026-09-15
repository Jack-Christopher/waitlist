from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import LoginAttempt
from app.seed import utcnow


class LoginThrottledError(Exception):
    pass


def assert_login_allowed(db: Session, ip: str | None, max_attempts: int, window_minutes: int) -> None:
    if not ip:
        return
    cutoff = utcnow() - timedelta(minutes=window_minutes)
    count = db.scalar(
        select(func.count(LoginAttempt.id)).where(
            LoginAttempt.ip == ip,
            LoginAttempt.created_at >= cutoff,
        )
    )
    if (count or 0) >= max_attempts:
        raise LoginThrottledError()


def record_failed_login(db: Session, ip: str | None, email: str) -> None:
    db.add(
        LoginAttempt(
            ip=ip,
            email=email.lower(),
            created_at=utcnow(),
        )
    )
    db.commit()
