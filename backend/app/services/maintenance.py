from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import TicketStatus, WaitTicket
from app.seed import ensure_utc, utcnow


def expire_stale_called_tickets(db: Session, timeout_seconds: int) -> int:
    cutoff = utcnow() - timedelta(seconds=timeout_seconds)
    stale = db.scalars(
        select(WaitTicket).where(
            WaitTicket.status == TicketStatus.called.value,
            WaitTicket.called_at.isnot(None),
        )
    ).all()
    count = 0
    now = utcnow()
    for ticket in stale:
        called_at = ensure_utc(ticket.called_at)
        if called_at <= cutoff:
            ticket.status = TicketStatus.no_show.value
            ticket.no_show_at = now
            count += 1
    if count:
        db.commit()
    return count


def apply_queue_maintenance(db: Session, settings: Settings) -> None:
    expire_stale_called_tickets(db, settings.call_timeout_seconds)
