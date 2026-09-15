from datetime import date, datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config import Settings
from app.deps import get_current_host, get_db, get_settings_dep
from app.models import HostUser, TicketStatus, WaitTicket
from app.schemas import HostQueueOut, HostTicketOut, QueueOrderIn, ReportOut
from app.services.queue import waiting_position
from app.services.reports import build_report
from app.services.tickets import TicketError, call_ticket, list_host_queue, reorder_queue

router = APIRouter(prefix="/api/v1/host", tags=["host"])


def _to_host_ticket(db: Session, ticket: WaitTicket) -> HostTicketOut:
    return HostTicketOut(
        id=ticket.id,
        display_name=ticket.display_name,
        phone_e164=ticket.phone_e164,
        party_size=ticket.party_size,
        status=ticket.status,
        position=waiting_position(db, ticket),
        joined_at=ticket.joined_at,
        called_at=ticket.called_at,
    )


@router.get("/queue", response_model=HostQueueOut)
def queue(
    host: HostUser = Depends(get_current_host),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
) -> HostQueueOut:
    tickets = list_host_queue(db, settings, host.restaurant_id)
    called = [_to_host_ticket(db, t) for t in tickets if t.status == TicketStatus.called.value]
    waiting = [_to_host_ticket(db, t) for t in tickets if t.status == TicketStatus.waiting.value]
    waiting.sort(key=lambda item: item.position or 0)
    on_the_way = [_to_host_ticket(db, t) for t in tickets if t.status == TicketStatus.on_the_way.value]
    return HostQueueOut(called=called, waiting=waiting, on_the_way=on_the_way)


@router.put("/queue/order")
def update_order(
    body: QueueOrderIn,
    host: HostUser = Depends(get_current_host),
    db: Session = Depends(get_db),
) -> dict:
    try:
        reorder_queue(db, host.restaurant_id, body.waiting_ids)
    except TicketError as err:
        raise HTTPException(status_code=err.status_code, detail=err.code) from err
    return {"ok": True}


@router.post("/tickets/{ticket_id}/call")
def call(
    ticket_id: int,
    host: HostUser = Depends(get_current_host),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return call_ticket(db, host.restaurant_id, ticket_id)
    except TicketError as err:
        raise HTTPException(status_code=err.status_code, detail=err.code) from err


@router.get("/reports", response_model=ReportOut)
def reports(
    day: date | None = Query(default=None),
    host: HostUser = Depends(get_current_host),
    db: Session = Depends(get_db),
) -> ReportOut:
    restaurant = host.restaurant
    target = day or datetime.now(ZoneInfo(restaurant.timezone)).date()
    return ReportOut(**build_report(db, restaurant, target))
