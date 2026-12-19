<div dir="rtl">

# 🔐 مستند کامل احراز هویت و دسترسی (Auth & Access Control)

## پروژه ISO-27001-AUDIT

---

# 🎯 هدف این سند

این سند به صورت کامل توضیح می‌دهد که:

* احراز هویت چگونه انجام می‌شود (Authentication)
* کنترل دسترسی چگونه انجام می‌شود (Authorization)
* ارتباط با Keycloak چگونه است
* نقش‌ها و tenant چگونه از JWT استخراج می‌شوند
* endpointهای امن چگونه کار می‌کنند
* چرا معماری فعلی انتخاب شده است

---

# 🧠 نمای کلی معماری

```text
Client
  │
  │ (login / refresh / logout)
  ▼
Auth API (FastAPI)
  │
  │ (forward)
  ▼
Keycloak
  │
  │ (JWT tokens)
  ▼
Client
  │
  │ Authorization: Bearer <token>
  ▼
Backend
  │
  ├── JWTValidator (authentication)
  ├── AccessControl (authorization)
  ▼
Protected Endpoints
```

---

# 🧱 اجزای اصلی سیستم

## 1) Keycloak (Identity Provider)

مسئول:

* احراز هویت کاربر
* تولید access token و refresh token
* نگهداری roles و groups

---

## 2) AuthService

مسئول:

* ارتباط با Keycloak
* پیاده‌سازی:

  * login
  * refresh
  * logout

```text
Backend → Keycloak → Token Response
```

---

## 3) JWTValidator

مسئول:

* اعتبارسنجی JWT
* بررسی:

  * signature (با JWKS)
  * issuer
  * expiration
  * audience

خروجی:

```python
claims: dict
```

---

## 4) AccessControl

مسئول:

* استخراج roleها از JWT
* استخراج tenant از JWT (groups)
* enforce کردن role

```python
roles = extract_roles(claims)
tenant = extract_tenant_group(claims)
```

---

## 5) API Layer

مسئول:

* orchestration
* ترکیب authentication + authorization

---

# 🔑 ساختار JWT

نمونه:

```json
{
  "sub": "user-id",
  "preferred_username": "javid",
  "groups": ["/org-aurora"],
  "resource_access": {
    "iso-audit-api": {
      "roles": ["editor"]
    }
  }
}
```

---

# 🏢 Multi-Tenant Design

## ❌ روش غلط:

```http
X-Tenant: aurora
```

## ✅ روش درست:

Tenant از JWT استخراج می‌شود:

```json
"groups": ["/org-aurora"]
```

---

## فرآیند resolve:

```text
JWT → groups → /org-aurora → organization
```

---

# 🧑‍💻 Role-Based Access Control (RBAC)

## ساختار roles:

```text
system
org_admin
editor
viewer
```

---

## استخراج role:

```python
resource_access[client_id]["roles"]
```

---

## مثال:

```json
{
  "resource_access": {
    "iso-audit-api": {
      "roles": ["editor"]
    }
  }
}
```

---

# 🔐 Authentication Flow

## Login

```http
POST /api/v1/auth/login
```

### Request

```json
{
  "username": "javid",
  "password": "password",
  "scope": "openid profile email"
}
```

### Response

```json
{
  "access_token": "...",
  "refresh_token": "...",
  "expires_in": 300
}
```

---

## Refresh

```http
POST /api/v1/auth/refresh
```

---

## Logout

```http
POST /api/v1/auth/logout
```

---

# 🔒 Protected Endpoints

## مثال: `/secure/me`

```python
claims = await jwt_validator.verify(request)

roles = access_control.extract_roles(claims)
tenant = access_control.extract_tenant_group(claims)
```

---

## Behavior

| وضعیت                   | نتیجه |
| ----------------------- | ----- |
| token معتبر + tenant    | 200   |
| token معتبر بدون tenant | 403   |
| token نامعتبر           | 401   |

---

# ⚠️ تصمیم مهم معماری (Design Decision)

## ❌ Principal استفاده نشده

### چرا؟

در حال حاضر:

* endpointها کم هستند
* duplication کم است
* claims مستقیم قابل استفاده هستند

---

## قانون:

```text
Abstraction should follow pain, not prediction
```

---

## نتیجه:

فعلاً:

```text
JWTValidator → claims
AccessControl → roles + tenant
Endpoint → response
```

---

## در آینده:

اگر duplication زیاد شد:

```text
Principal abstraction → قابل اضافه شدن
```

---

# 🧪 Testing Strategy

## 1) Unit Test

* JWTValidator (mock JWKS)
* AccessControl (mock claims)

---

## 2) API Test

* login
* refresh
* logout

---

## 3) Integration Test

* اتصال واقعی به Keycloak
* سناریوها:

```text
✔ login success
✔ login failure
✔ refresh success
✔ logout invalidates session
✔ RBAC enforcement
✔ tenant extraction
```

---

# 🚨 خطاهای استاندارد

| حالت              | status |
| ----------------- | ------ |
| بدون token        | 401    |
| token خراب        | 401    |
| token expired     | 401    |
| tenant missing    | 403    |
| role insufficient | 403    |

---

# 🧩 Dependency Injection

تمام componentها در `app.state` قرار می‌گیرند:

```python
app.state.jwt_validator
app.state.access_control
app.state.auth_service
```

---

# ⚙️ Bootstrap

تمام auth wiring در:

```python
configure_auth(app)
```

---

# ⚠️ نکات مهم

## 1) token در DB ذخیره نمی‌شود

چرا؟

* JWT stateless است
* Keycloak session را مدیریت می‌کند

---

## 2) tenant از frontend گرفته نمی‌شود

چرا؟

* قابل spoof است

---

## 3) refresh token باید امن نگهداری شود

---

# 📌 نتیجه نهایی

این معماری:

✔ scalable
✔ testable
✔ secure
✔ قابل توسعه

و پایه‌ای مناسب برای:

* RBAC پیشرفته
* multi-tenant isolation
* audit logging
* policy engine

---

# 🚀 قدم بعدی

در صورت نیاز:

* middleware-based auth
* policy-based authorization
* caching claims
* distributed auth

---

</div>


```python
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class Principal:
    sub: str
    username: str
    roles: list[str] = field(default_factory=list)
    tenant_group: str | None = None
    is_system: bool = False
    claims: dict[str, Any] = field(default_factory=dict)

    @property
    def is_tenant_scoped(self) -> bool:
        return not self.is_system and self.tenant_group is not None

    def has_role(self, *expected_roles: str) -> bool:
        return bool(set(expected_roles).intersection(self.roles))
```

```python
from iso_27001_audit.security.access_control import AccessControl, AccessControlError
from iso_27001_audit.security.principal import Principal


class PrincipalFactory:
    def __init__(self, access_control: AccessControl) -> None:
        self._access_control = access_control

    def from_claims(self, claims: dict) -> Principal:
        roles = sorted(self._access_control.extract_roles(claims))
        is_system = "system" in roles

        tenant_group: str | None = None
        try:
            tenant_group = self._access_control.extract_tenant_group(claims)
        except AccessControlError:
            if not is_system:
                raise

        return Principal(
            sub=str(claims.get("sub", "")),
            username=str(claims.get("preferred_username", "")),
            roles=roles,
            tenant_group=tenant_group,
            is_system=is_system,
            claims=claims,
        )
```

این مهم است. اینجا principal را از request می‌سازیم.
```python
from fastapi import HTTPException, Request, status

from iso_27001_audit.security.access_control import AccessControl, AccessControlError
from iso_27001_audit.security.jwt_validator import JWTValidator
from iso_27001_audit.security.principal import Principal
from iso_27001_audit.security.principal_factory import PrincipalFactory


class PrincipalResolver:
    def __init__(
        self,
        jwt_validator: JWTValidator,
        principal_factory: PrincipalFactory,
    ) -> None:
        self._jwt_validator = jwt_validator
        self._principal_factory = principal_factory

    async def resolve(self, request: Request) -> Principal:
        claims = await self._jwt_validator.verify(request)

        try:
            return self._principal_factory.from_claims(claims)
        except AccessControlError as exc:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc


def get_principal_resolver(request: Request) -> PrincipalResolver:
    resolver = getattr(request.app.state, "principal_resolver", None)
    if not isinstance(resolver, PrincipalResolver):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="PrincipalResolver not initialized on app.state",
        )
    return resolver


async def require_principal(request: Request) -> Principal:
    resolver = get_principal_resolver(request)
    return await resolver.resolve(request)
```

```python
from contextlib import asynccontextmanager

from fastapi import FastAPI

from iso_27001_audit.api.v1.router_wrapper import router as v1_router
from iso_27001_audit.config.setting import SettingsProvider
from iso_27001_audit.db.gateway import SqlAlchemyDatabaseGateway
from iso_27001_audit.logger.logger_wrapper import LoggerWrapper
from iso_27001_audit.security.access_control import AccessControl
from iso_27001_audit.security.jwks import JwksProvider
from iso_27001_audit.security.jwt_validator import JWTValidator
from iso_27001_audit.security.principal_factory import PrincipalFactory
from iso_27001_audit.security.principal_resolver import PrincipalResolver
from iso_27001_audit.utils.logger.setup import setup_logging


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    log = LoggerWrapper(__name__).get()

    settings_provider = SettingsProvider()
    settings = settings_provider.get_settings()

    jwks_provider = JwksProvider(
        jwks_url=str(settings["jwks_url"]),
        timeout_seconds=10.0,
        cache_ttl_seconds=300,
    )

    jwt_validator = JWTValidator(
        issuer=str(settings["issuer"]),
        client_id=str(settings["expected_audience"]),
        jwks_provider=jwks_provider,
        verify_aud=bool(settings["verify_aud"]),
        leeway_seconds=30,
    )

    access_control = AccessControl(
        client_id=str(settings["keycloak_client_id"]),
        required_group_prefix=str(settings["tenant_group_prefix"]),
    )

    principal_factory = PrincipalFactory(access_control=access_control)
    principal_resolver = PrincipalResolver(
        jwt_validator=jwt_validator,
        principal_factory=principal_factory,
    )

    db_gateway = SqlAlchemyDatabaseGateway(
        database_url=str(settings["database_url"]),
        echo=False,
    )
    db_gateway.create_schema()

    app.state.jwks_provider = jwks_provider
    app.state.jwt_validator = jwt_validator
    app.state.access_control = access_control
    app.state.principal_factory = principal_factory
    app.state.principal_resolver = principal_resolver
    app.state.db_gateway = db_gateway

    log.info("startup")
    yield
    log.info("shutdown")

    db_gateway.dispose()


app = FastAPI(
    title="iso-27001-audit",
    lifespan=lifespan,
)

app.include_router(v1_router, prefix="/api/v1")
```
```python
from fastapi import APIRouter, Depends, HTTPException, Request, status

from iso_27001_audit.security.principal import Principal
from iso_27001_audit.security.principal_resolver import require_principal

router = APIRouter(tags=["secure-multi-tenant"])


@router.get("/secure/me")
async def secure_me(
    principal: Principal = Depends(require_principal),
) -> dict:
    return {
        "ok": True,
        "sub": principal.sub,
        "username": principal.username,
        "roles": principal.roles,
        "is_system": principal.is_system,
        "tenant_group": principal.tenant_group,
    }


@router.get("/secure/audits")
async def secure_audits(
    request: Request,
    principal: Principal = Depends(require_principal),
) -> dict:
    requested_tenant_group = request.query_params.get("tenant_group")

    if principal.is_system:
        effective_tenant_group = requested_tenant_group or "__SYSTEM__"
    else:
        if principal.tenant_group is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Tenant group not found in JWT",
            )
        effective_tenant_group = principal.tenant_group

    return {
        "ok": True,
        "requested_tenant_group": requested_tenant_group,
        "effective_tenant_group": effective_tenant_group,
        "is_system": principal.is_system,
    }
```
پس login flow حرفه‌ای‌تر چه شکلی می‌شود؟
حالت فعلی ساده
```python
Client → Backend → Keycloak → Token → Client
```
حالت پخته‌تر
```python
Client → Backend → Keycloak validates credentials
       → Backend validates returned identity
       → Backend checks/provisions local user in DB
       → Backend returns success/token/session
```
یعنی بعد از login باید چه چک‌هایی بزنی؟

اگر بخواهی professional باشی، بعد از اینکه Keycloak گفت login ok:

باید بررسی کنی:
آیا این user در DB خودم وجود دارد؟
آیا active است؟
آیا عضو tenant درست است؟
آیا blocked نیست؟
آیا onboarding کامل شده؟
آیا role mapping با policy من سازگار است؟

vaghti user haro doros kardam in ghesmato ok mikonam vase alan kafie 