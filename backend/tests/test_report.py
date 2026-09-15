from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import WaitTicket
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
