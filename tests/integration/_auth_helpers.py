from __future__ import annotations

import base64
import json
import os
import time
import uuid
from typing import Any, Dict, Optional

import httpx


def env_required(name: str, default: Optional[str] = None) -> str:
    value = os.getenv(name, default)
    if value is None or not value.strip():
        raise RuntimeError(f"Missing env var: {name}")
    return value.strip()


BACKEND_BASE = env_required("BACKEND_BASE")
KEYCLOAK_BASE = env_required("KEYCLOAK_BASE")
REALM = env_required("KEYCLOAK_REALM")
CLIENT_ID = env_required("KEYCLOAK_CLIENT_ID")
ADMIN_USER = env_required("KEYCLOAK_ADMIN_USER", "admin_audit")
ADMIN_PASS = env_required("KEYCLOAK_ADMIN_PASS", "${KEYCLOAK_ADMIN_PASSWORD}")


def http_client() -> httpx.Client:
    return httpx.Client(timeout=20.0)


def unique_name(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


def wait_http_ok(url: str, timeout_seconds: int = 60) -> None:
    deadline = time.time() + timeout_seconds
    last_err: str = ""

    while time.time() < deadline:
        try:
            response = httpx.get(url, timeout=3.0)
            if 200 <= response.status_code < 500:
                return
            last_err = f"status={response.status_code}"
        except Exception as exc:  # noqa: BLE001
            last_err = str(exc)

        time.sleep(1)

    raise RuntimeError(f"Service not ready: {url} (last_err={last_err})")


def jwt_payload_unverified(token: str) -> Dict[str, Any]:
    parts = token.split(".")
    if len(parts) != 3:
        return {}

    payload_b64 = parts[1]
    padding = "=" * (-len(payload_b64) % 4)
    raw = base64.urlsafe_b64decode((payload_b64 + padding).encode("utf-8"))
    data = json.loads(raw.decode("utf-8"))

    return data if isinstance(data, dict) else {}


def password_grant(username: str, password: str) -> str:
    url = f"{KEYCLOAK_BASE}/realms/{REALM}/protocol/openid-connect/token"
    payload = {
        "grant_type": "password",
        "client_id": CLIENT_ID,
        "username": username,
        "password": password,
        "scope": "openid profile email",
    }

    with http_client() as client:
        response = client.post(
            url,
            data=payload,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        response.raise_for_status()

        body = response.json()
        token = body.get("access_token")
        if not isinstance(token, str) or len(token) < 50:
            raise RuntimeError("Missing access_token")

        return token


def admin_token() -> str:
    url = f"{KEYCLOAK_BASE}/realms/master/protocol/openid-connect/token"
    payload = {
        "grant_type": "password",
        "client_id": "admin-cli",
        "username": ADMIN_USER,
        "password": ADMIN_PASS,
    }

    with http_client() as client:
        response = client.post(
            url,
            data=payload,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        response.raise_for_status()

        body = response.json()
        token = body.get("access_token")
        if not isinstance(token, str) or len(token) < 50:
            raise RuntimeError("Missing admin access_token")

        return token


def client_uuid(admin_access_token: str) -> str:
    url = f"{KEYCLOAK_BASE}/admin/realms/{REALM}/clients"
    headers = {"Authorization": f"Bearer {admin_access_token}"}

    with http_client() as client:
        response = client.get(url, headers=headers, params={"clientId": CLIENT_ID})
        response.raise_for_status()

        data = response.json()
        if not isinstance(data, list) or not data:
            raise RuntimeError("Client not found")

        client_id = data[0].get("id")
        if not isinstance(client_id, str) or not client_id:
            raise RuntimeError("Client UUID missing")

        return client_id


def ensure_client_role(admin_access_token: str, client_id_uuid: str, role_name: str) -> None:
    headers = {
        "Authorization": f"Bearer {admin_access_token}",
        "Content-Type": "application/json",
    }
    get_url = f"{KEYCLOAK_BASE}/admin/realms/{REALM}/clients/{client_id_uuid}/roles/{role_name}"
    create_url = f"{KEYCLOAK_BASE}/admin/realms/{REALM}/clients/{client_id_uuid}/roles"

    with http_client() as client:
        existing = client.get(get_url, headers=headers)
        if existing.status_code == 200:
            return

        if existing.status_code != 404:
            raise RuntimeError(
                f"Unexpected GET role status: {existing.status_code} {existing.text}"
            )

        created = client.post(
            create_url,
            headers=headers,
            json={"name": role_name, "description": f"role {role_name}"},
        )
        if created.status_code not in (201, 409):
            raise RuntimeError(f"Cannot create role: {created.status_code} {created.text}")


def ensure_group(admin_access_token: str, group_name: str) -> str:
    headers = {
        "Authorization": f"Bearer {admin_access_token}",
        "Content-Type": "application/json",
    }
    list_url = f"{KEYCLOAK_BASE}/admin/realms/{REALM}/groups"
    group_path = f"/{group_name}"

    with http_client() as client:
        response = client.get(list_url, headers=headers)
        response.raise_for_status()
        groups = response.json()

        if isinstance(groups, list):
            for group in groups:
                if isinstance(group, dict) and group.get("path") == group_path:
                    group_id = group.get("id")
                    if isinstance(group_id, str) and group_id:
                        return group_id

        created = client.post(list_url, headers=headers, json={"name": group_name})
        if created.status_code not in (201, 204, 409):
            raise RuntimeError(f"Cannot create group: {created.status_code} {created.text}")

        response2 = client.get(list_url, headers=headers)
        response2.raise_for_status()
        groups2 = response2.json()

        if isinstance(groups2, list):
            for group in groups2:
                if isinstance(group, dict) and group.get("path") == group_path:
                    group_id = group.get("id")
                    if isinstance(group_id, str) and group_id:
                        return group_id

        raise RuntimeError("Group created but not found")


def create_user(admin_access_token: str, username: str, password: str) -> str:
    headers = {
        "Authorization": f"Bearer {admin_access_token}",
        "Content-Type": "application/json",
    }
    users_url = f"{KEYCLOAK_BASE}/admin/realms/{REALM}/users"

    with http_client() as client:
        created = client.post(
            users_url,
            headers=headers,
            json={
                "username": username,
                "enabled": True,
                "emailVerified": True,
                "email": f"{username}@example.com",
                "firstName": username,
                "lastName": "Test",
                "requiredActions": [],
                "credentials": [
                    {"type": "password", "value": password, "temporary": False}
                ],
            },
        )
        if created.status_code not in (201, 409):
            raise RuntimeError(f"Cannot create user: {created.status_code} {created.text}")

        response = client.get(users_url, headers=headers, params={"username": username})
        response.raise_for_status()

        users = response.json()
        if not isinstance(users, list) or not users:
            raise RuntimeError("User not found after create")

        user_id = users[0].get("id")
        if not isinstance(user_id, str) or not user_id:
            raise RuntimeError("User id missing")

        return user_id


def join_group(admin_access_token: str, user_id: str, group_id: str) -> None:
    headers = {"Authorization": f"Bearer {admin_access_token}"}
    url = f"{KEYCLOAK_BASE}/admin/realms/{REALM}/users/{user_id}/groups/{group_id}"

    with http_client() as client:
        response = client.put(url, headers=headers)
        if response.status_code not in (204, 409):
            raise RuntimeError(f"Cannot join group: {response.status_code} {response.text}")


def assign_client_role(
    admin_access_token: str,
    client_id_uuid: str,
    user_id: str,
    role_name: str,
) -> None:
    headers = {
        "Authorization": f"Bearer {admin_access_token}",
        "Content-Type": "application/json",
    }
    role_url = f"{KEYCLOAK_BASE}/admin/realms/{REALM}/clients/{client_id_uuid}/roles/{role_name}"
    map_url = (
        f"{KEYCLOAK_BASE}/admin/realms/{REALM}/users/{user_id}/role-mappings/clients/{client_id_uuid}"
    )

    with http_client() as client:
        role_response = client.get(role_url, headers=headers)
        role_response.raise_for_status()
        role_representation = role_response.json()

        mapped = client.post(map_url, headers=headers, json=[role_representation])
        if mapped.status_code not in (204, 409):
            raise RuntimeError(f"Cannot map role: {mapped.status_code} {mapped.text}")


def backend_get(
    path: str,
    token: str,
    params: Optional[Dict[str, str]] = None,
) -> httpx.Response:
    url = f"{BACKEND_BASE}{path}"
    headers = {"Authorization": f"Bearer {token}"}

    with http_client() as client:
        return client.get(url, headers=headers, params=params)


def backend_post(
    path: str,
    json_body: Dict[str, Any],
    token: Optional[str] = None,
) -> httpx.Response:
    url = f"{BACKEND_BASE}{path}"
    headers: Dict[str, str] = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    with http_client() as client:
        return client.post(url, headers=headers, json=json_body)