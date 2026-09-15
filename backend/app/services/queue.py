from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import TicketStatus, WaitTicket
from app.services.eta import estimate_wait_minutes


def waiting_position(db: Session, ticket: WaitTicket) -> int | None:
    if ticket.status == TicketStatus.called.value:
        return 0
    if ticket.status != TicketStatus.waiting.value:
        return None
    ahead = db.scalar(
        select(func.count(WaitTicket.id)).where(
            WaitTicket.restaurant_id == ticket.restaurant_id,
            WaitTicket.status == TicketStatus.waiting.value,
            WaitTicket.sort_order < ticket.sort_order,
        )
    )
    return int(ahead or 0) + 1


def next_sort_order(db: Session, restaurant_id: int) -> float:
    current = db.scalar(
        select(func.max(WaitTicket.sort_order)).where(
            WaitTicket.restaurant_id == restaurant_id,
            WaitTicket.status == TicketStatus.waiting.value,
        )
    )
    return float(current or 0) + 1.0


def ticket_payload(db: Session, ticket: WaitTicket) -> dict:
    status = ticket.status
    return {
        "token": ticket.public_token,
        "display_name": ticket.display_name,
        "party_size": ticket.party_size,
        "status": status,
        "position": waiting_position(db, ticket),
        "eta_minutes": estimate_wait_minutes(db, ticket),
        "can_cancel": status in (TicketStatus.waiting.value, TicketStatus.called.value),
        "can_confirm": status == TicketStatus.called.value,
    }


def reorder_waiting(db: Session, restaurant_id: int, waiting_ids: list[int]) -> None:
    if len(waiting_ids) != len(set(waiting_ids)):
        raise ValueError("duplicate_ids")

    waiting = db.scalars(
        select(WaitTicket).where(
            WaitTicket.restaurant_id == restaurant_id,
            WaitTicket.status == TicketStatus.waiting.value,
        )
    ).all()
    expected = {ticket.id for ticket in waiting}
    if set(waiting_ids) != expected:
        raise ValueError("invalid_order")

    by_id = {ticket.id: ticket for ticket in waiting}
    for index, ticket_id in enumerate(waiting_ids, start=1):
        by_id[ticket_id].sort_order = float(index)
