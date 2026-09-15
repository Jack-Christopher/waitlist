from fastapi.testclient import TestClient

from tests.conftest import auth_header


def test_login_ok(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "host@localhost", "password": "changeme"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]


def test_login_rejects_bad_password(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "host@localhost", "password": "wrong"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "invalid_credentials"


def test_host_routes_require_auth(client: TestClient) -> None:
    assert client.get("/api/v1/host/queue").status_code == 401
    assert client.get("/api/v1/host/reports").status_code == 401


def test_me_returns_seeded_host(client: TestClient) -> None:
    response = client.get("/api/v1/auth/me", headers=auth_header(client))
    assert response.status_code == 200
    body = response.json()
    assert body["email"] == "host@localhost"
    assert body["restaurant_slug"] == "demo"
