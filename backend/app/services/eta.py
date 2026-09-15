"""Deferred: live ETA from wait_time_samples by weekday/hour.

The first cut always returns None so the guest UI can already render the
nullable field. Samples are still persisted when a guest confirms.
"""

from sqlalchemy.orm import Session

from app.models import WaitTicket


def estimate_wait_minutes(_db: Session, _ticket: WaitTicket) -> int | None:
    return None
