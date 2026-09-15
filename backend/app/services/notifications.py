"""Deferred: WhatsApp call buttons and daily report email.

The first cut exposes the same guest actions and host report from the UI.
Jobs table is already in the schema for a later worker (retries/timeouts).
"""


def enqueue_whatsapp_call(_ticket_id: int) -> None:
    return None


def enqueue_daily_report(_restaurant_id: int, _date_iso: str) -> None:
    return None
