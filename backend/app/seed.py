from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.config import Settings
from app.models import HostUser, Restaurant
from app.security import hash_password, verify_password


def seed_if_empty(db: Session, settings: Settings) -> None:
    restaurant = db.query(Restaurant).filter(Restaurant.slug == settings.restaurant_slug).one_or_none()
    if restaurant is None:
        restaurant = Restaurant(
            slug=settings.restaurant_slug,
            name=settings.restaurant_name,
            timezone=settings.restaurant_timezone,
            host_report_email=settings.host_email,
        )
        db.add(restaurant)
        db.flush()

    host = db.query(HostUser).filter(HostUser.email == settings.host_email).one_or_none()
    if host is None:
        db.add(
            HostUser(
                restaurant_id=restaurant.id,
                email=settings.host_email.lower(),
                password_hash=hash_password(settings.host_password),
            )
        )
    elif not verify_password(settings.host_password, host.password_hash):
        host.password_hash = hash_password(settings.host_password)

    db.commit()


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)
