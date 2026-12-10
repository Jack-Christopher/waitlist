import uuid
from pathlib import Path

import httpx
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from app.models import Restaurant, WaitTicket
from tests.conftest import auth_header, join


def test_join_assigns_positions(client: TestClient) -> None:
    first = join(client, national="612345678", name="Ana")
    second = join(client, national="612345679", name="Luis", device="device-test-0002")
    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["position"] == 1
    assert first.json()["status"] == "waiting"
    assert first.json()["can_cancel"] is True
    assert first.json()["can_confirm"] is False
    assert first.json()["eta_minutes"] is None
    assert second.json()["position"] == 2


def test_join_rejects_duplicate_active_phone(client: TestClient) -> None:
    assert join(client).status_code == 201
    again = join(client, device="device-test-0002")
    assert again.status_code == 409
    assert again.json()["detail"] == "phone_already_in_queue"


def test_cancelled_phone_can_join_again(client: TestClient) -> None:
    created = join(client)
    token = created.json()["token"]
    assert client.post(f"/api/v1/tickets/{token}/cancel").status_code == 200
    again = join(client, device="device-test-0002")
    assert again.status_code == 201


def test_join_rejects_invalid_phone(client: TestClient) -> None:
    response = join(client, national="12")
    assert response.status_code == 422


def test_join_unknown_restaurant(client: TestClient) -> None:
    response = client.post(
        "/api/v1/restaurants/missing/tickets",
        json={
            "display_name": "Ana",
            "country_code": "+34",
            "national_number": "612345678",
            "party_size": 2,
            "device_id": "device-test-0001",
        },
    )
    assert response.status_code == 404


def test_device_throttle(client: TestClient) -> None:
    numbers = ["612345671", "612345672", "612345673", "612345674"]
    statuses = [join(client, national=number).status_code for number in numbers]
    assert statuses[:3] == [201, 201, 201]
    assert statuses[3] == 429


def test_join_stores_e164(client: TestClient) -> None:
    response = join(client, national="612 345 678", country="+34")
    assert response.status_code == 201
    queue = client.get("/api/v1/host/queue", headers=auth_header(client))
    assert queue.status_code == 200
    assert queue.json()["waiting"][0]["phone_e164"] == "+34612345678"


def test_active_phone_unique_per_restaurant_until_cancel(client: TestClient) -> None:
    first = join(client)
    assert first.status_code == 201
    duplicate = join(client, device="device-test-0002")
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"] == "phone_already_in_queue"

    SessionLocal = client.app.state.SessionLocal
    db = SessionLocal()
    try:
        db.add(Restaurant(slug="otro", name="Otro local", timezone="America/Lima"))
        db.commit()
    finally:
        db.close()

    other = client.post(
        "/api/v1/restaurants/otro/tickets",
        json={
            "display_name": "Ana",
            "country_code": "+34",
            "national_number": "612345678",
            "party_size": 2,
            "device_id": "device-test-0004",
        },
    )
    assert other.status_code == 201

    assert client.post(f"/api/v1/tickets/{first.json()['token']}/cancel").status_code == 200
    again = join(client, device="device-test-0003")
    assert again.status_code == 201


def test_guest_url_uses_opaque_token(client: TestClient) -> None:
    created = join(client)
    assert created.status_code == 201
    token = created.json()["token"]
    uuid.UUID(token)
    assert "612345678" not in token
    by_phone = client.get("/api/v1/tickets/+34612345678")
    assert by_phone.status_code == 404
    by_token = client.get(f"/api/v1/tickets/{token}")
    assert by_token.status_code == 200
    assert "phone_e164" not in by_token.json()


def test_join_does_not_call_whatsapp_http(client: TestClient, monkeypatch) -> None:
    def fail_get(*_args, **_kwargs):
        raise AssertionError("whatsapp http")

    monkeypatch.setattr(httpx.Client, "get", fail_get)
    monkeypatch.setattr(httpx.AsyncClient, "get", fail_get)
    response = join(client, national="612345681", device="device-test-0099")
    assert response.status_code == 201


def test_postgres_ddl_unique_is_not_a_partial_index() -> None:
    ddl = Path(__file__).resolve().parents[1].joinpath("ddl", "postgres_active_phone.sql").read_text()
    create_unique = ddl.upper().split("CREATE UNIQUE", 1)[1]
    assert "ACTIVE_PHONE" in ddl.upper()
    assert "RESTAURANT_ID" in ddl.upper()
    assert "WHERE" not in create_unique

    compiled = str(CreateTable(WaitTicket.__table__).compile(dialect=postgresql.dialect()))
    assert "active_phone" in compiled
    assert "uq_wait_tickets_restaurant_active_phone" in compiled
