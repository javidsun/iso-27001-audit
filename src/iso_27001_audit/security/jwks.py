import time
from typing import Any

import httpx


class JwksProviderError(Exception):
    pass


class JwksProvider:
    def __init__(self, jwks_url: str, timeout_seconds: float = 10.0, cache_ttl_seconds: int = 300) -> None:
        self._jwks_url = jwks_url
        self._timeout_seconds = timeout_seconds
        self._cache_ttl_seconds = cache_ttl_seconds
        self._cache: dict[str, Any] | None = None
        self._cached_at: float = 0.0

    async def get(self) -> dict[str, Any]:
        now = time.time()
        if self._cache is not None and (now - self._cached_at) < self._cache_ttl_seconds:
            return self._cache

        try:
            async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
                response = await client.get(self._jwks_url)
                response.raise_for_status()
                payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise JwksProviderError("Unable to fetch JWKS") from exc

        if not isinstance(payload, dict) or "keys" not in payload:
            raise JwksProviderError("Invalid JWKS payload")

        self._cache = payload
        self._cached_at = now
        return payload
