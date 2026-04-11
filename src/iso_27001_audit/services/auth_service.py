from typing import Protocol

from iso_27001_audit.adapters.keycloak.client import KeycloakClient
from iso_27001_audit.schemas.auth import TokenResponse


class LoginAuditWriter(Protocol):
    async def record_success(self, username: str) -> None: ...
    async def record_failure(self, username: str, reason: str) -> None: ...


class NullLoginAuditWriter:
    async def record_success(self, username: str) -> None:
        return None

    async def record_failure(self, username: str, reason: str) -> None:
        return None


class AuthService:
    def __init__(
        self,
        keycloak_client: KeycloakClient,
        audit_writer: LoginAuditWriter | None = None,
    ) -> None:
        self._keycloak_client = keycloak_client
        self._audit_writer = audit_writer or NullLoginAuditWriter()

    async def login(self, username: str, password: str, scope: str) -> TokenResponse:
        try:
            payload = await self._keycloak_client.password_login(
                username=username,
                password=password,
                scope=scope,
            )
        except Exception as exc:
            await self._audit_writer.record_failure(username=username, reason=str(exc))
            raise

        await self._audit_writer.record_success(username=username)
        return TokenResponse.model_validate(payload)

    async def refresh(self, refresh_token: str) -> TokenResponse:
        payload = await self._keycloak_client.refresh_token(refresh_token=refresh_token)
        return TokenResponse.model_validate(payload)

    async def logout(self, refresh_token: str) -> None:
        await self._keycloak_client.logout(refresh_token)
