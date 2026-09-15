from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def make_settings(tmp_path: Path, **overrides) -> Settings:
    values = {
        "secret_key": "test-secret",
        "database_url": f"sqlite:///{tmp_path / 'test.db'}",
        "cors_origins": "http://test",
        "host_email": "host@localhost",
        "host_password": "changeme",
        "restaurant_slug": "demo",
        "restaurant_name": "Casa Demo",
        "restaurant_timezone": "America/Lima",
        "whatsapp_check_enabled": False,
        "join_max_per_device_hour": 3,
        "join_max_per_ip_hour": 50,
        "call_timeout_seconds": 300,
        "login_max_attempts": 10,
        "login_window_minutes": 15,
        "jwt_expire_minutes": 60,
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


@pytest.fixture
def client(tmp_path: Path) -> Generator[TestClient, None, None]:
    app = create_app(make_settings(tmp_path))
    with TestClient(app) as test_client:
        yield test_client


def auth_header(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "host@localhost", "password": "changeme"},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def join(
    client: TestClient,
    *,
    national: str = "612345678",
    device: str = "device-test-0001",
    name: str = "Ana",
    party: int = 2,
    country: str = "+34",
):
    return client.post(
        f"/api/v1/restaurants/demo/tickets",
        json={
            "display_name": name,
            "country_code": country,
            "national_number": national,
            "party_size": party,
            "device_id": device,
        },
    )
