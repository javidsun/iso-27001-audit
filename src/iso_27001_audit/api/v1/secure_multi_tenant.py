from fastapi import APIRouter, Depends, HTTPException, Request, status

from iso_27001_audit.security.access_control import AccessControl, AccessControlError
from iso_27001_audit.security.jwt_validator import JWTValidator

router = APIRouter(tags=["secure-multi-tenant"])

# NOTE:
# We intentionally do NOT introduce a Principal abstraction here yet.
#
# Reason:
# At the current stage of the project, the auth flow is still simple enough:
# - JWTValidator is responsible for authentication / token validation
# - AccessControl is responsible for authorization concerns
#   such as role extraction and tenant-group extraction
# - the endpoint assembles the response directly from claims
#
# Adding a Principal object right now would only wrap the same data
# without adding meaningful value, and would increase abstraction
# before there is real duplication or complexity.
#
# Rule:
# Introduce Principal only when multiple endpoints need the same
# assembled auth context repeatedly and duplication becomes real.
# Abstraction should follow pain, not prediction.


def _get_access_control(request: Request) -> AccessControl:
    access_control = getattr(request.app.state, "access_control", None)
    if not isinstance(access_control, AccessControl):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="AccessControl not initialized on app.state",
        )
    return access_control


def _get_jwt_validator(request: Request) -> JWTValidator:
    jwt_validator = getattr(request.app.state, "jwt_validator", None)
    if not isinstance(jwt_validator, JWTValidator):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="JWTValidator not initialized on app.state",
        )
    return jwt_validator


def require_access_control(request: Request) -> AccessControl:
    return _get_access_control(request)


def require_jwt_validator(request: Request) -> JWTValidator:
    return _get_jwt_validator(request)


@router.get("/secure/me")
async def secure_me(
    request: Request,
    access_control: AccessControl = Depends(require_access_control),
    jwt_validator: JWTValidator = Depends(require_jwt_validator),
) -> dict:
    claims = await jwt_validator.verify(request)

    roles = access_control.extract_roles(claims)
    is_system = "system" in roles

    tenant_group: str | None = None
    try:
        tenant_group = access_control.extract_tenant_group(claims)
    except AccessControlError:
        if not is_system:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Tenant group not found in JWT",
            )

    return {
        "ok": True,
        "sub": claims.get("sub"),
        "username": claims.get("preferred_username"),
        "roles": sorted(roles),
        "is_system": is_system,
        "tenant_group": tenant_group,
    }


@router.get("/secure/audits")
async def secure_audits(
    request: Request,
    access_control: AccessControl = Depends(require_access_control),
    jwt_validator: JWTValidator = Depends(require_jwt_validator),
) -> dict:
    claims = await jwt_validator.verify(request)

    roles = access_control.extract_roles(claims)
    is_system = "system" in roles

    tenant_group: str | None = None
    try:
        tenant_group = access_control.extract_tenant_group(claims)
    except AccessControlError:
        if not is_system:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Tenant group not found in JWT",
            )

    requested_tenant_group = request.query_params.get("tenant_group")

    if is_system:
        effective_tenant_group = requested_tenant_group or "__SYSTEM__"
    else:
        if tenant_group is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Tenant group not found in JWT",
            )
        effective_tenant_group = tenant_group

    return {
        "ok": True,
        "requested_tenant_group": requested_tenant_group,
        "effective_tenant_group": effective_tenant_group,
        "is_system": is_system,
    }