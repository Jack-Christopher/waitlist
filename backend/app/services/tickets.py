from __future__ import annotations

import uuid
from zoneinfo import ZoneInfo

import phonenumbers
from phonenumbers import NumberParseException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.config import Settings
from app.models import ACTIVE_STATUSES, Restaurant, TicketStatus, WaitTicket, WaitTimeSample
from app.seed import ensure_utc, utcnow
from app.services import notifications
from app.services.queue import next_sort_order, ticket_payload, waiting_position
from app.services.maintenance import apply_queue_maintenance
from app.services.queue import reorder_waiting
from app.services.throttle import (
    ThrottledError,
    assert_device_allowed,
    assert_ip_allowed,
    record_join_attempt,
)
from app.services.whatsapp import WhatsAppChecker


class TicketError(Exception):
    def __init__(self, code: str, status_code: int) -> None:
        self.code = code
        self.status_code = status_code
        super().__init__(code)


def normalize_e164(country_code: str, national_number: str) -> str:
    raw = f"{country_code.strip()}{national_number.strip()}"
    if not raw.startswith("+"):
        raw = f"+{raw.lstrip('+')}"
    digits_only = "".join(ch for ch in national_number if ch.isdigit())
    if not digits_only:
        raise TicketError("invalid_phone", 422)
    try:
        parsed = phonenumbers.parse(raw, None)
    except NumberParseException as exc:
        raise TicketError("invalid_phone", 422) from exc
    if not phonenumbers.is_valid_number(parsed):
        raise TicketError("invalid_phone", 422)
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)


def _get_restaurant_by_slug(db: Session, slug: str) -> Restaurant:
    restaurant = db.scalar(select(Restaurant).where(Restaurant.slug == slug))
    if restaurant is None:
        raise TicketError("restaurant_not_found", 404)
    return restaurant


def _get_ticket_by_token(db: Session, token: str) -> WaitTicket:
    ticket = db.scalar(
        select(WaitTicket)
        .options(joinedload(WaitTicket.restaurant))
        .where(WaitTicket.public_token == token)
    )
    if ticket is None:
        raise TicketError("ticket_not_found", 404)
    return ticket


def _get_ticket_for_host(db: Session, restaurant_id: int, ticket_id: int) -> WaitTicket:
    ticket = db.scalar(
        select(WaitTicket).where(
            WaitTicket.id == ticket_id,
            WaitTicket.restaurant_id == restaurant_id,
        )
    )
    if ticket is None:
        raise TicketError("ticket_not_found", 404)
    return ticket


def _record_wait_sample(db: Session, ticket: WaitTicket) -> None:
    end = ensure_utc(ticket.responded_at or ticket.called_at or ticket.joined_at)
    start = ensure_utc(ticket.joined_at)
    wait_minutes = max((end - start).total_seconds() / 60.0, 0.0)
    local_dt = end.astimezone(ZoneInfo(ticket.restaurant.timezone))
    db.add(
        WaitTimeSample(
            restaurant_id=ticket.restaurant_id,
            weekday=local_dt.weekday(),
            hour=local_dt.hour,
            wait_minutes=wait_minutes,
            recorded_at=end,
        )
    )


async def join_queue(
    db: Session,
    settings: Settings,
    checker: WhatsAppChecker,
    slug: str,
    display_name: str,
    country_code: str,
    national_number: str,
    party_size: int,
    device_id: str,
    join_ip: str | None,
) -> dict:
    restaurant = _get_restaurant_by_slug(db, slug)
    phone = normalize_e164(country_code, national_number)

    try:
        assert_device_allowed(db, restaurant.id, device_id, settings.join_max_per_device_hour)
        assert_ip_allowed(db, restaurant.id, join_ip, settings.join_max_per_ip_hour)
    except ThrottledError as exc:
        raise TicketError("too_many_join_attempts", 429) from exc

    if settings.whatsapp_check_enabled and not await checker.has_whatsapp(phone):
        raise TicketError("phone_without_whatsapp", 422)

    existing = db.scalar(
        select(WaitTicket).where(
            WaitTicket.restaurant_id == restaurant.id,
            WaitTicket.phone_e164 == phone,
            WaitTicket.status.in_(ACTIVE_STATUSES),
        )
    )
    if existing is not None:
        raise TicketError("phone_already_in_queue", 409)

    ticket = WaitTicket(
        public_token=str(uuid.uuid4()),
        restaurant_id=restaurant.id,
        display_name=display_name.strip(),
        phone_e164=phone,
        party_size=party_size,
        status=TicketStatus.waiting.value,
        sort_order=next_sort_order(db, restaurant.id),
        device_id=device_id,
        join_ip=join_ip,
        joined_at=utcnow(),
    )
    db.add(ticket)
    record_join_attempt(db, restaurant.id, device_id, join_ip)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise TicketError("phone_already_in_queue", 409) from exc
    db.refresh(ticket)
    return ticket_payload(db, ticket)


def get_ticket(db: Session, settings: Settings, token: str) -> dict:
    apply_queue_maintenance(db, settings)
    ticket = _get_ticket_by_token(db, token)
    payload = ticket_payload(db, ticket)
    payload["restaurant_slug"] = ticket.restaurant.slug
    return payload


def cancel_ticket(db: Session, token: str) -> dict:
    ticket = _get_ticket_by_token(db, token)
    if ticket.status not in (TicketStatus.waiting.value, TicketStatus.called.value):
        raise TicketError("invalid_transition", 409)
    ticket.status = TicketStatus.cancelled.value
    ticket.cancelled_at = utcnow()
    db.commit()
    db.refresh(ticket)
    return ticket_payload(db, ticket)


def confirm_ticket(db: Session, token: str) -> dict:
    ticket = _get_ticket_by_token(db, token)
    if ticket.status != TicketStatus.called.value:
        raise TicketError("invalid_transition", 409)
    now = utcnow()
    ticket.status = TicketStatus.on_the_way.value
    ticket.responded_at = now
    _record_wait_sample(db, ticket)
    db.commit()
    db.refresh(ticket)
    return ticket_payload(db, ticket)


def call_ticket(db: Session, restaurant_id: int, ticket_id: int) -> dict:
    ticket = _get_ticket_for_host(db, restaurant_id, ticket_id)
    if ticket.status != TicketStatus.waiting.value:
        raise TicketError("invalid_transition", 409)
    ticket.status = TicketStatus.called.value
    ticket.called_at = utcnow()
    notifications.enqueue_whatsapp_call(ticket.id)
    db.commit()
    db.refresh(ticket)
    return {
        "id": ticket.id,
        "status": ticket.status,
        "position": waiting_position(db, ticket),
    }


def reorder_queue(db: Session, restaurant_id: int, waiting_ids: list[int]) -> None:
    try:
        reorder_waiting(db, restaurant_id, waiting_ids)
    except ValueError as exc:
        code = str(exc)
        if code == "duplicate_ids":
            raise TicketError("duplicate_ids", 422) from exc
        raise TicketError("invalid_order", 422) from exc
    db.commit()


def list_host_queue(db: Session, settings: Settings, restaurant_id: int) -> list[WaitTicket]:
    apply_queue_maintenance(db, settings)
    return db.scalars(
        select(WaitTicket)
        .where(WaitTicket.restaurant_id == restaurant_id)
        .order_by(WaitTicket.sort_order.asc(), WaitTicket.joined_at.asc())
    ).all()
