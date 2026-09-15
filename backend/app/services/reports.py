from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Restaurant, TicketStatus, WaitTicket
from app.seed import ensure_utc


def _day_bounds(day: date, timezone_name: str) -> tuple[datetime, datetime]:
    tz = ZoneInfo(timezone_name)
    start = datetime.combine(day, time.min, tzinfo=tz).astimezone(timezone.utc).replace(tzinfo=None)
    return start, start + timedelta(days=1)


def build_report(db: Session, restaurant: Restaurant, day: date) -> dict:
    start, end = _day_bounds(day, restaurant.timezone)

    joined = db.scalar(
        select(func.count(WaitTicket.id)).where(
            WaitTicket.restaurant_id == restaurant.id,
            WaitTicket.joined_at >= start,
            WaitTicket.joined_at < end,
        )
    )
    seated = db.scalar(
        select(func.count(WaitTicket.id)).where(
            WaitTicket.restaurant_id == restaurant.id,
            WaitTicket.status == TicketStatus.on_the_way.value,
            WaitTicket.responded_at >= start,
            WaitTicket.responded_at < end,
        )
    )
    left = db.scalar(
        select(func.count(WaitTicket.id)).where(
            WaitTicket.restaurant_id == restaurant.id,
            WaitTicket.status == TicketStatus.cancelled.value,
            WaitTicket.cancelled_at >= start,
            WaitTicket.cancelled_at < end,
        )
    )
    no_shows = db.scalar(
        select(func.count(WaitTicket.id)).where(
            WaitTicket.restaurant_id == restaurant.id,
            WaitTicket.status == TicketStatus.no_show.value,
            WaitTicket.no_show_at >= start,
            WaitTicket.no_show_at < end,
        )
    )

    seated_tickets = db.scalars(
        select(WaitTicket).where(
            WaitTicket.restaurant_id == restaurant.id,
            WaitTicket.status == TicketStatus.on_the_way.value,
            WaitTicket.responded_at >= start,
            WaitTicket.responded_at < end,
        )
    ).all()
    waits: list[float] = []
    for ticket in seated_tickets:
        if ticket.responded_at is None:
            continue
        waits.append(
            (ensure_utc(ticket.responded_at) - ensure_utc(ticket.joined_at)).total_seconds() / 60.0
        )
    avg = round(sum(waits) / len(waits), 1) if waits else None

    return {
        "date": day.isoformat(),
        "joined": int(joined or 0),
        "seated": int(seated or 0),
        "left_without_sitting": int(left or 0),
        "no_shows": int(no_shows or 0),
        "avg_wait_minutes": avg,
    }
