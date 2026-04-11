from fastapi import APIRouter, Depends, HTTPException, Request, status

from iso_27001_audit.adapters.keycloak.client import KeycloakClientError
from iso_27001_audit.schemas.auth import (
    AuthErrorResponse,
    LoginRequest,
    LogoutRequest,
    RefreshTokenRequest,
    TokenResponse,
)
from iso_27001_audit.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


def get_auth_service(request: Request) -> AuthService:
    auth_service = getattr(request.app.state, "auth_service", None)
    if not isinstance(auth_service, AuthService):
        raise HTTPException(status_code=500, detail="AuthService is not configured")
    return auth_service


@router.post(
    "/login",
    response_model=TokenResponse,
    responses={401: {"model": AuthErrorResponse}, 502: {"model": AuthErrorResponse}},
)
async def login(
    payload: LoginRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    try:
        return await auth_service.login(
            username=payload.username,
            password=payload.password,
            scope=payload.scope,
        )
    except KeycloakClientError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post(
    "/refresh",
    response_model=TokenResponse,
    responses={401: {"model": AuthErrorResponse}, 502: {"model": AuthErrorResponse}},
)
async def refresh(
    payload: RefreshTokenRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    try:
        return await auth_service.refresh(refresh_token=payload.refresh_token)
    except KeycloakClientError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={401: {"model": AuthErrorResponse}, 502: {"model": AuthErrorResponse}},
)
async def logout(
    payload: LogoutRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> None:
    try:
        await auth_service.logout(refresh_token=payload.refresh_token)
    except KeycloakClientError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc