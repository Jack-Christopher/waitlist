from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Restaurant, WaitTicket
from app.seed import utcnow
from app.services.maintenance import expire_stale_called_tickets
from tests.conftest import auth_header, join


def test_report_counts_until_now(client: TestClient) -> None:
    headers = auth_header(client)
    ana = join(client, national="612345678", name="Ana")
    luis = join(client, national="612345679", name="Luis", device="device-test-0002")
    join(client, national="612345680", name="Mia", device="device-test-0003")

    queue = client.get("/api/v1/host/queue", headers=headers).json()
    by_name = {item["display_name"]: item["id"] for item in queue["waiting"]}

    client.post(f"/api/v1/host/tickets/{by_name['Ana']}/call", headers=headers)
    assert client.post(f"/api/v1/tickets/{ana.json()['token']}/confirm").status_code == 200
    assert client.post(f"/api/v1/tickets/{luis.json()['token']}/cancel").status_code == 200

    client.post(f"/api/v1/host/tickets/{by_name['Mia']}/call", headers=headers)
    SessionLocal = client.app.state.SessionLocal
    db: Session = SessionLocal()
    try:
        mia = db.get(WaitTicket, by_name["Mia"])
        assert mia is not None
        mia.called_at = utcnow() - timedelta(minutes=6)
        db.commit()
        expire_stale_called_tickets(db, client.app.state.settings.call_timeout_seconds)
    finally:
        db.close()

    report = client.get("/api/v1/host/reports", headers=headers)
    assert report.status_code == 200
    body = report.json()
    assert body["joined"] == 3
    assert body["seated"] == 1
    assert body["left_without_sitting"] == 1
    assert body["no_shows"] == 1
    assert body["avg_wait_minutes"] is not None


def test_report_day_uses_restaurant_timezone(client: TestClient, monkeypatch) -> None:
    instant = datetime(2026, 11, 27, 2, 30, tzinfo=timezone.utc)

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            if tz is None:
                return instant.replace(tzinfo=None)
            return instant.astimezone(tz)

    monkeypatch.setattr("app.routers.host.datetime", Frozen)

    assert join(client, name="Ana").status_code == 201
    SessionLocal = client.app.state.SessionLocal
    db: Session = SessionLocal()
    try:
        restaurant = db.scalar(select(Restaurant).where(Restaurant.slug == "demo"))
        ticket = db.scalar(select(WaitTicket).where(WaitTicket.display_name == "Ana"))
        assert restaurant is not None and ticket is not None
        restaurant.timezone = "America/Lima"
        ticket.joined_at = instant
        db.commit()
    finally:
        db.close()

    headers = auth_header(client)
    local_day = client.get("/api/v1/host/reports", headers=headers)
    assert local_day.status_code == 200
    assert local_day.json()["date"] == "2026-11-26"
    assert local_day.json()["joined"] == 1

    utc_day = client.get("/api/v1/host/reports", headers=headers, params={"day": "2026-11-27"})
    assert utc_day.json()["joined"] == 0
