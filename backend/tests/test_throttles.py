from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import join, make_settings


def test_ip_throttle_blocks_after_limit(tmp_path: Path) -> None:
    app = create_app(make_settings(tmp_path, join_max_per_device_hour=50, join_max_per_ip_hour=3))
    with TestClient(app) as client:
        numbers = ["612345671", "612345672", "612345673", "612345674"]
        devices = [f"device-ip-{index:04d}" for index in range(4)]
        statuses = [
            join(client, national=numbers[i], device=devices[i]).status_code for i in range(4)
        ]
        assert statuses[:3] == [201, 201, 201]
        assert statuses[3] == 429


def test_login_rate_limit(tmp_path: Path) -> None:
    app = create_app(make_settings(tmp_path, login_max_attempts=3, login_window_minutes=15))
    with TestClient(app) as client:
        for _ in range(3):
            response = client.post(
                "/api/v1/auth/login",
                json={"email": "host@localhost", "password": "wrong"},
            )
            assert response.status_code == 401
        blocked = client.post(
            "/api/v1/auth/login",
            json={"email": "host@localhost", "password": "wrong"},
        )
        assert blocked.status_code == 429
        assert blocked.json()["detail"] == "too_many_login_attempts"
