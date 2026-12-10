import enum
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class TicketStatus(str, enum.Enum):
    waiting = "waiting"
    called = "called"
    on_the_way = "on_the_way"
    cancelled = "cancelled"
    no_show = "no_show"


ACTIVE_STATUSES = (
    TicketStatus.waiting.value,
    TicketStatus.called.value,
    TicketStatus.on_the_way.value,
)


class Restaurant(Base):
    __tablename__ = "restaurants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    timezone: Mapped[str] = mapped_column(String(64), default="America/Lima")
    host_report_email: Mapped[str | None] = mapped_column(String(255), nullable=True)

    hosts: Mapped[list["HostUser"]] = relationship(back_populates="restaurant")
    tickets: Mapped[list["WaitTicket"]] = relationship(back_populates="restaurant")


class HostUser(Base):
    __tablename__ = "host_users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurants.id"), index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))

    restaurant: Mapped[Restaurant] = relationship(back_populates="hosts")


class WaitTicket(Base):
    __tablename__ = "wait_tickets"
    __table_args__ = (
        UniqueConstraint(
            "restaurant_id",
            "active_phone",
            name="uq_wait_tickets_restaurant_active_phone",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    public_token: Mapped[str] = mapped_column(String(36), unique=True, index=True)
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurants.id"), index=True)
    display_name: Mapped[str] = mapped_column(String(80))
    phone_e164: Mapped[str] = mapped_column(String(20), index=True)
    # E.164 while waiting/called/on_the_way; NULL once the ticket leaves the active set.
    # NULL does not collide in PostgreSQL or SQLite, so seated/cancelled/no_show can rejoin.
    active_phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    party_size: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(32), index=True, default=TicketStatus.waiting.value)
    sort_order: Mapped[float] = mapped_column(Float)
    device_id: Mapped[str] = mapped_column(String(64), index=True)
    join_ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    called_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    no_show_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    restaurant: Mapped[Restaurant] = relationship(back_populates="tickets")


class JoinAttempt(Base):
    __tablename__ = "join_attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurants.id"), index=True)
    device_id: Mapped[str] = mapped_column(String(64), index=True)
    ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class LoginAttempt(Base):
    __tablename__ = "login_attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ip: Mapped[str | None] = mapped_column(String(64), index=True)
    email: Mapped[str] = mapped_column(String(255), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class WaitTimeSample(Base):
    """Stored on confirm so a later ETA feature has day/hour history without a backfill."""

    __tablename__ = "wait_time_samples"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurants.id"), index=True)
    weekday: Mapped[int] = mapped_column(Integer)
    hour: Mapped[int] = mapped_column(Integer)
    wait_minutes: Mapped[float] = mapped_column(Float)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Job(Base):
    """Outbox placeholder for WhatsApp/email workers (not wired in the first cut)."""

    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    type: Mapped[str] = mapped_column(String(64), index=True)
    payload: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(32), default="pending", index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, default=5)
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=30)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    next_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
