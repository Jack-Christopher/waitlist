from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.services.whatsapp import RejectAllWhatsAppChecker
from tests.conftest import join, make_settings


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


def test_whatsapp_check_can_block_join(tmp_path: Path) -> None:
    app = create_app(make_settings(tmp_path, whatsapp_check_enabled=True))
    app.state.whatsapp_checker = RejectAllWhatsAppChecker()
    with TestClient(app) as client:
        response = join(client)
        assert response.status_code == 422
        assert response.json()["detail"] == "phone_without_whatsapp"
