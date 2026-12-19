from __future__ import annotations

import secrets

import pytest

from ._auth_helpers import (
    admin_token,
    assign_client_role,
    backend_get,
    client_uuid,
    create_user,
    ensure_client_role,
    ensure_group,
    env_required,
    join_group,
    jwt_payload_unverified,
    password_grant,
    unique_name,
)


@pytest.mark.integration
def test_system_user_can_access_cross_tenant() -> None:
    token = password_grant(
        env_required("KEYCLOAK_USERNAME"),
        env_required("KEYCLOAK_PASSWORD"),
    )

    payload = jwt_payload_unverified(token)
    groups = payload.get("groups")
    assert isinstance(groups, list), payload
    assert "/org-javid" in groups, payload

    response = backend_get("/api/v1/secure/me", token)
    assert response.status_code == 200, response.text

    body = response.json()
    assert body["ok"] is True
    assert body["is_system"] is True
    assert body["tenant_group"] == "/org-javid"
    assert "system" in body["roles"]

    response2 = backend_get(
        "/api/v1/secure/audits",
        token,
        params={"tenant_group": "/org-hack"},
    )
    assert response2.status_code == 200, response2.text

    body2 = response2.json()
    assert body2["ok"] is True
    assert body2["is_system"] is True
    assert body2["requested_tenant_group"] == "/org-hack"
    assert body2["effective_tenant_group"] == "/org-hack"


@pytest.mark.integration
def test_editor_user_gets_tenant_from_group_claim() -> None:
    admin = admin_token()
    client_id_uuid = client_uuid(admin)

    ensure_client_role(admin, client_id_uuid, "editor")
    group_id = ensure_group(admin, "org-aurora")

    username = unique_name("editor")
    password = secrets.token_urlsafe(24) + "Aa1!"

    user_id = create_user(admin, username, password)
    join_group(admin, user_id, group_id)
    assign_client_role(admin, client_id_uuid, user_id, "editor")

    token = password_grant(username, password)
    payload = jwt_payload_unverified(token)

    groups = payload.get("groups")
    assert isinstance(groups, list), payload
    assert "/org-aurora" in groups, payload

    response = backend_get("/api/v1/secure/me", token)
    assert response.status_code == 200, response.text

    body = response.json()
    assert body["ok"] is True
    assert body["is_system"] is False
    assert body["tenant_group"] == "/org-aurora"
    assert "editor" in body["roles"]

    response2 = backend_get(
        "/api/v1/secure/audits",
        token,
        params={"tenant_group": "/org-hack"},
    )
    assert response2.status_code == 200, response2.text

    body2 = response2.json()
    assert body2["ok"] is True
    assert body2["is_system"] is False
    assert body2["requested_tenant_group"] == "/org-hack"
    assert body2["effective_tenant_group"] == "/org-aurora"


@pytest.mark.integration
def test_viewer_without_tenant_group_is_forbidden_on_secure_me() -> None:
    admin = admin_token()
    client_id_uuid = client_uuid(admin)

    ensure_client_role(admin, client_id_uuid, "viewer")

    username = unique_name("viewer")
    password = secrets.token_urlsafe(24) + "Aa1!"

    user_id = create_user(admin, username, password)
    assign_client_role(admin, client_id_uuid, user_id, "viewer")

    token = password_grant(username, password)

    response = backend_get("/api/v1/secure/me", token)
    assert response.status_code == 403, response.text


@pytest.mark.integration
def test_viewer_without_tenant_group_is_forbidden_on_secure_audits() -> None:
    admin = admin_token()
    client_id_uuid = client_uuid(admin)

    ensure_client_role(admin, client_id_uuid, "viewer")

    username = unique_name("viewer_audits")
    password = secrets.token_urlsafe(24) + "Aa1!"

    user_id = create_user(admin, username, password)
    assign_client_role(admin, client_id_uuid, user_id, "viewer")

    token = password_grant(username, password)

    response = backend_get(
        "/api/v1/secure/audits",
        token,
        params={"tenant_group": "/org-anything"},
    )
    assert response.status_code == 403, response.text


@pytest.mark.integration
def test_secure_me_returns_401_without_token() -> None:
    import httpx
    from ._auth_helpers import BACKEND_BASE

    response = httpx.get(f"{BACKEND_BASE}/api/v1/secure/me", timeout=10.0)
    assert response.status_code == 401, response.text


@pytest.mark.integration
def test_secure_me_returns_401_with_invalid_token() -> None:
    response = backend_get("/api/v1/secure/me", "this-is-not-a-valid-jwt")
    assert response.status_code == 401, response.text