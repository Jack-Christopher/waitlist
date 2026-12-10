import threading

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.models import Job, WaitTicket
from app.services.tickets import TicketError, call_ticket
from tests.conftest import auth_header, join


def test_confirm_rejected_while_waiting(client: TestClient) -> None:
    token = join(client).json()["token"]
    response = client.post(f"/api/v1/tickets/{token}/confirm")
    assert response.status_code == 409
    assert response.json()["detail"] == "invalid_transition"


def test_call_sets_position_zero_and_allows_confirm(client: TestClient) -> None:
    created = join(client, name="Ana")
    ticket_id = _id_from_queue(client, "Ana")
    called = client.post(f"/api/v1/host/tickets/{ticket_id}/call", headers=auth_header(client))
    assert called.status_code == 200
    assert called.json()["position"] == 0

    token = created.json()["token"]
    guest = client.get(f"/api/v1/tickets/{token}")
    assert guest.json()["position"] == 0
    assert guest.json()["can_confirm"] is True
    assert guest.json()["can_cancel"] is True

    confirmed = client.post(f"/api/v1/tickets/{token}/confirm")
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == "on_the_way"
    assert confirmed.json()["can_confirm"] is False
    assert confirmed.json()["can_cancel"] is False
    cancel_after = client.post(f"/api/v1/tickets/{token}/cancel")
    assert cancel_after.status_code == 409


def test_cancel_promotes_the_next_guest(client: TestClient) -> None:
    first = join(client, national="612345678", name="Ana")
    second = join(client, national="612345679", name="Luis", device="device-test-0002")
    assert second.json()["position"] == 2
    client.post(f"/api/v1/tickets/{first.json()['token']}/cancel")
    promoted = client.get(f"/api/v1/tickets/{second.json()['token']}")
    assert promoted.json()["position"] == 1


def test_cancel_after_call(client: TestClient) -> None:
    created = join(client, name="Ana")
    ticket_id = _id_from_queue(client, "Ana")
    client.post(f"/api/v1/host/tickets/{ticket_id}/call", headers=auth_header(client))
    cancelled = client.post(f"/api/v1/tickets/{created.json()['token']}/cancel")
    assert cancelled.json()["status"] == "cancelled"
    assert cancelled.json()["can_cancel"] is False


def test_concurrent_calls_one_wins(client: TestClient) -> None:
    created = join(client, name="Ana")
    token = created.json()["token"]
    ticket_id = _id_from_queue(client, "Ana")
    SessionLocal = client.app.state.SessionLocal
    db = SessionLocal()
    try:
        ticket = db.get(WaitTicket, ticket_id)
        assert ticket is not None
        restaurant_id = ticket.restaurant_id
    finally:
        db.close()

    barrier = threading.Barrier(2)
    codes: list[int] = []

    def once() -> None:
        session = SessionLocal()
        try:
            barrier.wait(timeout=5)
            try:
                call_ticket(session, restaurant_id, ticket_id)
                codes.append(200)
            except TicketError as err:
                codes.append(err.status_code)
        finally:
            session.close()

    threads = [threading.Thread(target=once), threading.Thread(target=once)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(codes) == [200, 409]
    body = client.get(f"/api/v1/tickets/{token}").json()
    assert body["status"] == "called"
    db = SessionLocal()
    try:
        called = db.scalar(
            select(func.count(WaitTicket.id)).where(
                WaitTicket.id == ticket_id,
                WaitTicket.status == "called",
            )
        )
        jobs = db.scalar(select(func.count(Job.id)).where(Job.type == "whatsapp_call"))
    finally:
        db.close()
    assert called == 1
    assert jobs == 0


def test_call_unknown_ticket(client: TestClient) -> None:
    response = client.post("/api/v1/host/tickets/999/call", headers=auth_header(client))
    assert response.status_code == 404


def _id_from_queue(client: TestClient, name: str) -> int:
    queue = client.get("/api/v1/host/queue", headers=auth_header(client))
    assert queue.status_code == 200
    for group in ("waiting", "called", "on_the_way"):
        for item in queue.json()[group]:
            if item["display_name"] == name:
                return item["id"]
    raise AssertionError(f"{name} not in queue")
