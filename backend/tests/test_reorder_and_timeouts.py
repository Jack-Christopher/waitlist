from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import WaitTicket
from app.seed import utcnow
from app.services.maintenance import expire_stale_called_tickets
from tests.conftest import auth_header, join


def test_reorder_waiting_changes_positions(client: TestClient) -> None:
    first = join(client, national="612345678", name="Ana")
    second = join(client, national="612345679", name="Luis", device="device-test-0002")
    assert first.json()["position"] == 1
    assert second.json()["position"] == 2

    headers = auth_header(client)
    queue = client.get("/api/v1/host/queue", headers=headers).json()
    ids = [item["id"] for item in queue["waiting"]]
    assert len(ids) == 2
    reversed_ids = list(reversed(ids))
    assert client.put("/api/v1/host/queue/order", headers=headers, json={"waiting_ids": reversed_ids}).status_code == 200

    assert client.get(f"/api/v1/tickets/{first.json()['token']}").json()["position"] == 2
    assert client.get(f"/api/v1/tickets/{second.json()['token']}").json()["position"] == 1


def test_auto_no_show_after_call_timeout(client: TestClient) -> None:
    created = join(client, name="Ana")
    token = created.json()["token"]
    headers = auth_header(client)
    ticket_id = _id_from_queue(client, "Ana")
    client.post(f"/api/v1/host/tickets/{ticket_id}/call", headers=headers)

    SessionLocal = client.app.state.SessionLocal
    db: Session = SessionLocal()
    try:
        ticket = db.get(WaitTicket, ticket_id)
        assert ticket is not None
        ticket.called_at = utcnow() - timedelta(minutes=6)
        db.commit()
        expire_stale_called_tickets(db, client.app.state.settings.call_timeout_seconds)
    finally:
        db.close()

    body = client.get(f"/api/v1/tickets/{token}").json()
    assert body["status"] == "no_show"
    assert body["can_cancel"] is False


def _id_from_queue(client: TestClient, name: str) -> int:
    queue = client.get("/api/v1/host/queue", headers=auth_header(client))
    for group in ("waiting", "called", "on_the_way"):
        for item in queue.json()[group]:
            if item["display_name"] == name:
                return item["id"]
    raise AssertionError(f"{name} not in queue")
