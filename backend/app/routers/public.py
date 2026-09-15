from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.deps import get_db, get_settings_dep, get_whatsapp_checker
from app.models import Restaurant
from app.schemas import JoinTicketIn, TicketOut
from app.services.tickets import TicketError, cancel_ticket, confirm_ticket, get_ticket, join_queue
from app.services.whatsapp import WhatsAppChecker

router = APIRouter(prefix="/api/v1", tags=["public"])


def _raise(err: TicketError) -> None:
    raise HTTPException(status_code=err.status_code, detail=err.code) from err


@router.get("/restaurants/{slug}")
def restaurant_public(slug: str, db: Session = Depends(get_db)) -> dict:
    restaurant = db.scalar(select(Restaurant).where(Restaurant.slug == slug))
    if restaurant is None:
        raise HTTPException(status_code=404, detail="restaurant_not_found")
    return {"slug": restaurant.slug, "name": restaurant.name}


@router.post("/restaurants/{slug}/tickets", response_model=TicketOut, status_code=201)
async def create_ticket(
    slug: str,
    body: JoinTicketIn,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    checker: WhatsAppChecker = Depends(get_whatsapp_checker),
) -> TicketOut:
    join_ip = request.client.host if request.client else None
    try:
        payload = await join_queue(
            db,
            settings,
            checker,
            slug=slug,
            display_name=body.display_name,
            country_code=body.country_code,
            national_number=body.national_number,
            party_size=body.party_size,
            device_id=body.device_id,
            join_ip=join_ip,
        )
    except TicketError as err:
        _raise(err)
    return TicketOut(**payload)


@router.get("/tickets/{token}", response_model=TicketOut)
def read_ticket(
    token: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
) -> TicketOut:
    try:
        return TicketOut(**get_ticket(db, settings, token))
    except TicketError as err:
        _raise(err)


@router.post("/tickets/{token}/cancel", response_model=TicketOut)
def cancel(token: str, db: Session = Depends(get_db)) -> TicketOut:
    try:
        return TicketOut(**cancel_ticket(db, token))
    except TicketError as err:
        _raise(err)


@router.post("/tickets/{token}/confirm", response_model=TicketOut)
def confirm(token: str, db: Session = Depends(get_db)) -> TicketOut:
    try:
        return TicketOut(**confirm_ticket(db, token))
    except TicketError as err:
        _raise(err)
