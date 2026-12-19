from typing import Any

from fastapi import HTTPException, Request
import jwt
from jwt import ExpiredSignatureError, InvalidTokenError
from jwt.algorithms import RSAAlgorithm

from iso_27001_audit.security.jwks import JwksProvider


class JwtValidationError(Exception):
    pass


class JwtValidator:
    def __init__(
        self,
        issuer: str,
        client_id: str,
        jwks_provider: JwksProvider,
        verify_aud: bool = False,
        leeway_seconds: int = 30,
    ) -> None:
        self._issuer = issuer.rstrip("/")
        self._client_id = client_id
        self._jwks_provider = jwks_provider
        self._verify_aud = verify_aud
        self._leeway_seconds = leeway_seconds

    @staticmethod
    def _extract_bearer_token(request: Request) -> str:
        auth = request.headers.get("Authorization")
        if not auth:
            raise HTTPException(status_code=401, detail="Missing Authorization header")

        if not auth.lower().startswith("bearer "):
            raise HTTPException(status_code=401, detail="Invalid Authorization scheme (Bearer)")

        token = auth[7:].strip()
        if not token:
            raise HTTPException(status_code=401, detail="Missing Bearer token")

        return token

    async def validate_access_token(self, token: str) -> dict[str, Any]:
        try:
            unverified_header = jwt.get_unverified_header(token)
        except InvalidTokenError as exc:
            raise JwtValidationError("Invalid JWT header") from exc

        kid = unverified_header.get("kid")
        if not isinstance(kid, str) or not kid:
            raise JwtValidationError("JWT header missing kid")

        jwks = await self._jwks_provider.get()
        public_key = self._resolve_public_key(jwks, kid)

        try:
            claims = jwt.decode(
                token,
                key=public_key,
                algorithms=["RS256"],
                issuer=self._issuer,
                audience=self._client_id if self._verify_aud else None,
                options={"verify_aud": self._verify_aud},
                leeway=self._leeway_seconds,
            )
        except ExpiredSignatureError as exc:
            raise JwtValidationError("Token expired") from exc
        except InvalidTokenError as exc:
            raise JwtValidationError("Token validation failed") from exc

        if not self._verify_aud:
            aud = claims.get("aud")
            azp = claims.get("azp")
            if aud not in (None, self._client_id) and azp != self._client_id:
                raise JwtValidationError("Token audience mismatch")

        return claims

    async def verify(self, request: Request) -> dict[str, Any]:
        token = self._extract_bearer_token(request)

        try:
            payload = await self.validate_access_token(token)
        except JwtValidationError as exc:
            raise HTTPException(status_code=401, detail=str(exc)) from exc

        request.state.user = payload
        return payload

    @staticmethod
    def _resolve_public_key(jwks: dict[str, Any], kid: str) -> Any:
        keys = jwks.get("keys", [])
        if not isinstance(keys, list):
            raise JwtValidationError("Invalid JWKS format")

        for key in keys:
            if isinstance(key, dict) and key.get("kid") == kid:
                return RSAAlgorithm.from_jwk(key)

        raise JwtValidationError("Signing key not found (kid mismatch)")


# backward compatibility with old imports
JWTValidator = JwtValidator