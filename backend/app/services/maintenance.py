from datetime import timedelta

from sqlalchemy import select, update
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
        if called_at > cutoff:
            continue
        rows = db.execute(
            update(WaitTicket)
            .where(
                WaitTicket.id == ticket.id,
                WaitTicket.status == TicketStatus.called.value,
            )
            .values(
                status=TicketStatus.no_show.value,
                no_show_at=now,
                active_phone=None,
            )
            .returning(WaitTicket.id)
        ).all()
        count += len(rows)
    if count:
        db.commit()
        db.expire_all()
    return count


def apply_queue_maintenance(db: Session, settings: Settings) -> None:
    expire_stale_called_tickets(db, settings.call_timeout_seconds)
