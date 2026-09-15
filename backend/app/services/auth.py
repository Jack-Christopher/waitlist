from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import HostUser
from app.security import verify_password


def authenticate_host(db: Session, email: str, password: str) -> HostUser | None:
    host = db.scalar(select(HostUser).where(HostUser.email == email.lower()))
    if host is None or not verify_password(password, host.password_hash):
        return None
    return host
