from typing import Any

import httpx


class KeycloakClientError(Exception):
    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.status_code = status_code


class KeycloakClient:
    def __init__(
        self,
        token_url: str,
        logout_url: str,
        client_id: str,
        client_secret: str,
        timeout_seconds: float = 10.0,
    ) -> None:
        self._token_url = token_url
        self._logout_url = logout_url
        self._client_id = client_id
        self._client_secret = client_secret
        self._timeout_seconds = timeout_seconds

    async def password_login(self, username: str, password: str, scope: str) -> dict[str, Any]:
        return await self._post_form(
            self._token_url,
            {
                "grant_type": "password",
                "client_id": self._client_id,
                "client_secret": self._client_secret,
                "username": username,
                "password": password,
                "scope": scope,
            },
        )

    async def refresh_token(self, refresh_token: str) -> dict[str, Any]:
        return await self._post_form(
            self._token_url,
            {
                "grant_type": "refresh_token",
                "client_id": self._client_id,
                "client_secret": self._client_secret,
                "refresh_token": refresh_token,
            },
        )

    async def logout(self, refresh_token: str) -> None:
        await self._post_form(
            self._logout_url,
            {
                "client_id": self._client_id,
                "client_secret": self._client_secret,
                "refresh_token": refresh_token,
            },
            expect_json=False,
        )

    async def _post_form(
        self,
        url: str,
        form_data: dict[str, Any],
        *,
        expect_json: bool = True,
    ) -> dict[str, Any]:
        try:
            async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
                response = await client.post(url, data=form_data)
        except httpx.HTTPError as exc:
            raise KeycloakClientError("Unable to reach Keycloak", status_code=502) from exc

        if response.status_code >= 400:
            raise KeycloakClientError(
                message=self._extract_error(response),
                status_code=401 if response.status_code in {400, 401} else 502,
            )

        if not expect_json:
            return {}

        payload = self._safe_json(response)
        if not payload:
            raise KeycloakClientError("Empty token response from Keycloak", status_code=502)

        return payload

    @staticmethod
    def _safe_json(response: httpx.Response) -> dict[str, Any]:
        try:
            parsed = response.json()
        except ValueError:
            return {}
        return parsed if isinstance(parsed, dict) else {}

    @classmethod
    def _extract_error(cls, response: httpx.Response) -> str:
        payload = cls._safe_json(response)

        error_description = payload.get("error_description")
        if isinstance(error_description, str) and error_description.strip():
            return error_description

        error = payload.get("error")
        if isinstance(error, str) and error.strip():
            return error

        body = response.text.strip()
        return body or "Keycloak request failed"
