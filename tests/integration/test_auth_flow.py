import os
import time
from typing import Any

import httpx
import pytest


def _env(name: str, default: str) -> str:
    value = os.getenv(name, default).strip()
    if not value:
        raise RuntimeError(f"Missing env var: {name}")
    return value


def _wait_http_ok(url: str, timeout_seconds: int = 60) -> None:
    deadline = time.time() + timeout_seconds
    last_error = ""

    while time.time() < deadline:
        try:
            response = httpx.get(url, timeout=3.0)
            if 200 <= response.status_code < 500:
                return
            last_error = f"status={response.status_code}"
        except Exception as exc:
            last_error = str(exc)

        time.sleep(1)

    raise RuntimeError(f"Service not ready: {url} (last_error={last_error})")


@pytest.mark.integration
def test_auth_login_returns_access_and_refresh_tokens() -> None:
    backend_base = _env("BACKEND_BASE", "http://iso-audit-backend:8003")
    username = _env("KEYCLOAK_USERNAME", "javid")
    password = _env("KEYCLOAK_PASSWORD", "${KEYCLOAK_PASSWORD}")

    _wait_http_ok(f"{backend_base}/api/v1/health", timeout_seconds=60)

    response = httpx.post(
        f"{backend_base}/api/v1/auth/login",
        json={
            "username": username,
            "password": password,
            "scope": "openid profile email",
        },
        timeout=10.0,
    )

    assert response.status_code == 200, response.text

    body: dict[str, Any] = response.json()
    assert isinstance(body.get("access_token"), str)
    assert body["access_token"]
    assert isinstance(body.get("refresh_token"), str)
    assert body["refresh_token"]
    assert body.get("token_type") == "Bearer"


@pytest.mark.integration
def test_auth_refresh_returns_new_tokens() -> None:
    backend_base = _env("BACKEND_BASE", "http://iso-audit-backend:8003")
    username = _env("KEYCLOAK_USERNAME", "javid")
    password = _env("KEYCLOAK_PASSWORD", "${KEYCLOAK_PASSWORD}")

    _wait_http_ok(f"{backend_base}/api/v1/health", timeout_seconds=60)

    login_response = httpx.post(
        f"{backend_base}/api/v1/auth/login",
        json={
            "username": username,
            "password": password,
            "scope": "openid profile email",
        },
        timeout=10.0,
    )
    assert login_response.status_code == 200, login_response.text

    login_body: dict[str, Any] = login_response.json()
    refresh_token = login_body.get("refresh_token")
    assert isinstance(refresh_token, str)
    assert refresh_token

    refresh_response = httpx.post(
        f"{backend_base}/api/v1/auth/refresh",
        json={
            "refresh_token": refresh_token,
        },
        timeout=10.0,
    )

    assert refresh_response.status_code == 200, refresh_response.text

    refresh_body: dict[str, Any] = refresh_response.json()
    assert isinstance(refresh_body.get("access_token"), str)
    assert refresh_body["access_token"]
    assert isinstance(refresh_body.get("refresh_token"), str)
    assert refresh_body["refresh_token"]
    assert refresh_body.get("token_type") == "Bearer"


@pytest.mark.integration
def test_auth_logout_returns_204() -> None:
    backend_base = _env("BACKEND_BASE", "http://iso-audit-backend:8003")
    username = _env("KEYCLOAK_USERNAME", "javid")
    password = _env("KEYCLOAK_PASSWORD", "${KEYCLOAK_PASSWORD}")

    _wait_http_ok(f"{backend_base}/api/v1/health", timeout_seconds=60)

    login_response = httpx.post(
        f"{backend_base}/api/v1/auth/login",
        json={
            "username": username,
            "password": password,
            "scope": "openid profile email",
        },
        timeout=10.0,
    )
    assert login_response.status_code == 200, login_response.text

    login_body: dict[str, Any] = login_response.json()
    refresh_token = login_body.get("refresh_token")
    assert isinstance(refresh_token, str)
    assert refresh_token

    logout_response = httpx.post(
        f"{backend_base}/api/v1/auth/logout",
        json={
            "refresh_token": refresh_token,
        },
        timeout=10.0,
    )

    assert logout_response.status_code == 204, logout_response.text


@pytest.mark.integration
def test_auth_login_with_invalid_credentials_returns_401() -> None:
    backend_base = _env("BACKEND_BASE", "http://iso-audit-backend:8003")

    _wait_http_ok(f"{backend_base}/api/v1/health", timeout_seconds=60)

    response = httpx.post(
        f"{backend_base}/api/v1/auth/login",
        json={
            "username": "invalid-user",
            "password": "invalid-pass",
            "scope": "openid profile email",
        },
        timeout=10.0,
    )

    assert response.status_code == 401, response.text