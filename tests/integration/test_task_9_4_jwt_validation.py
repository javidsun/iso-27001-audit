from __future__ import annotations

from typing import Dict

from ._auth_helpers import (
    BACKEND_BASE,
    env_required,
    password_grant,
    wait_http_ok,
)

import httpx


def test_task_9_4_secure_ping_returns_200_with_valid_token() -> None:
    realm_username = env_required("KEYCLOAK_USERNAME", "javid")
    realm_password = env_required("KEYCLOAK_PASSWORD", "${KEYCLOAK_PASSWORD}")

    wait_http_ok(f"{BACKEND_BASE}/api/v1/health", timeout_seconds=60)

    token = password_grant(realm_username, realm_password)

    response = httpx.get(
        f"{BACKEND_BASE}/api/v1/secure/ping",
        headers={"Authorization": f"Bearer {token}"},
        timeout=10.0,
    )

    assert response.status_code == 200, response.text

    body: Dict[str, object] = response.json()
    assert body.get("ok") is True, body