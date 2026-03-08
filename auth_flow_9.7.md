<div dir="rtl">

# مستند کامل جریان احراز هویت (Auth Flow) — پروژه ISO-27001-AUDIT

## هدف این سند

این فایل برای مستندسازی کامل جریان احراز هویت در پروژه **ISO-27001-AUDIT** نوشته شده است تا هر توسعه‌دهنده، تستر یا عضو تیم بتواند دقیقاً بفهمد:

- کاربر چگونه لاگین می‌کند
- توکن دسترسی (**Access Token**) چگونه دریافت می‌شود
- توکن نوسازی (**Refresh Token**) چگونه استفاده می‌شود
- خروج (**Logout**) دقیقاً چه رفتاری دارد
- APIهای محافظت‌شده چگونه با توکن فراخوانی می‌شوند
- Tenant چگونه از داخل JWT استخراج می‌شود
- نقش‌ها (**Roles**) چگونه از توکن خوانده می‌شوند

---

# 1) نمای کلی معماری احراز هویت

در این پروژه:

- **Keycloak** نقش **Identity Provider** را دارد
- **FastAPI** نقش Backend API را دارد
- توکن‌های **JWT Bearer** برای دسترسی به endpointهای محافظت‌شده استفاده می‌شوند
- Tenant از **frontend** دریافت نمی‌شود
- Tenant از claim مربوط به **groups** در JWT استخراج می‌شود
- Roleها از claim مربوط به **resource_access** در JWT استخراج می‌شوند

معماری کلی به این شکل است:

```text
Frontend
   │
   │ login request
   ▼
Backend
   │
   │ proxy auth request
   ▼
Keycloak
   │
   │ access_token + refresh_token
   ▼
Frontend / Client
   │
   │ Authorization: Bearer <access_token>
   ▼
Backend
   │
   │ JWT validation + tenant resolution + role extraction
   ▼
Protected API
```

---

# 2) اجزای اصلی احراز هویت

## 2.1) Access Token

توکنی است که برای فراخوانی APIهای محافظت‌شده استفاده می‌شود.

ویژگی‌ها:

- عمر کوتاه‌تر دارد
- در هدر استاندارد Authorization ارسال می‌شود
- Backend آن را اعتبارسنجی می‌کند

نمونه استفاده:

```http
Authorization: Bearer <access_token>
```

---

## 2.2) Refresh Token

توکنی است که برای گرفتن access token جدید استفاده می‌شود.

ویژگی‌ها:

- عمر طولانی‌تری نسبت به access token دارد
- وقتی access token منقضی شد استفاده می‌شود
- معمولاً در endpoint مربوط به refresh ارسال می‌شود

---

## 2.3) JWT Validation

Backend برای اعتبارسنجی JWT این موارد را بررسی می‌کند:

- امضای توکن (**Signature**) با استفاده از **JWKS**
- مقدار **issuer**
- زمان انقضا (**exp**)
- در صورت فعال بودن، **audience**
- ساختار استاندارد header و token

---

# 3) Login Flow

## 3.1) توضیح مفهومی

در فرآیند login:

1. کاربر نام کاربری و رمز عبور را ارسال می‌کند
2. Backend درخواست را به Keycloak forward می‌کند
3. Keycloak اگر اطلاعات معتبر باشند، این موارد را برمی‌گرداند:
   - access_token
   - refresh_token
   - expires_in
   - refresh_expires_in
   - token_type
4. کلاینت access token را برای درخواست‌های بعدی استفاده می‌کند

---

## 3.2) Endpoint ورود در Backend

```http
POST /api/v1/auth/login
```

---

## 3.3) Request نمونه

```json
{
  "username": "javid",
  "password": "${KEYCLOAK_PASSWORD}",
  "scope": "openid profile email"
}
```

---

## 3.4) Response نمونه

```json
{
  "access_token": "eyJhbGciOiJSUzI1NiIs...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIs...",
  "expires_in": 300,
  "refresh_expires_in": 1800,
  "token_type": "Bearer",
  "scope": "openid profile email"
}
```

---

## 3.5) اتفاقی که در Backend می‌افتد

Backend در endpoint ورود:

- payload را از کلاینت می‌گیرد
- درخواست را به token endpoint در Keycloak ارسال می‌کند
- پاسخ Keycloak را بدون تغییر اساسی به کلاینت برمی‌گرداند

یعنی Backend در این لایه، خودش credential را validate نمی‌کند؛ این کار توسط Keycloak انجام می‌شود.

---

# 4) استفاده از Access Token برای APIهای محافظت‌شده

بعد از login، کلاینت باید access token را در هدر استاندارد زیر ارسال کند:

```http
Authorization: Bearer <access_token>
```

---

## 4.1) مثال endpoint محافظت‌شده

```http
GET /api/v1/secure/ping
```

---

## 4.2) کاری که Backend هنگام دریافت درخواست انجام می‌دهد

Backend مراحل زیر را طی می‌کند:

1. بررسی می‌کند که هدر Authorization وجود داشته باشد
2. بررسی می‌کند که scheme برابر `Bearer` باشد
3. JWT را decode و validate می‌کند
4. groups را از JWT استخراج می‌کند
5. tenant واقعی را از روی groups و دیتابیس پیدا می‌کند
6. roleها را از claim مربوط به `resource_access` استخراج می‌کند
7. اگر همه‌چیز معتبر بود، اجازه عبور به endpoint می‌دهد

---

# 5) Token Refresh Flow

## 5.1) توضیح مفهومی

Access token عمر کوتاهی دارد.  
وقتی منقضی شد، کلاینت نباید کاربر را مجبور کند دوباره login کند، مگر اینکه refresh token هم دیگر معتبر نباشد.

در این حالت:

1. کلاینت refresh token را به Backend می‌فرستد
2. Backend درخواست را به Keycloak forward می‌کند
3. Keycloak یک access token جدید، و بسته به تنظیمات، refresh token جدید برمی‌گرداند

---

## 5.2) Endpoint نوسازی توکن

```http
POST /api/v1/auth/refresh
```

---

## 5.3) Request نمونه

```json
{
  "refresh_token": "YOUR_REFRESH_TOKEN"
}
```

---

## 5.4) Response نمونه

```json
{
  "access_token": "NEW_ACCESS_TOKEN",
  "refresh_token": "NEW_REFRESH_TOKEN",
  "expires_in": 300,
  "refresh_expires_in": 1800,
  "token_type": "Bearer"
}
```

---

## 5.5) رفتار صحیح سمت کلاینت

پس از refresh موفق:

- access token قبلی باید با access token جدید جایگزین شود
- اگر refresh token جدید برگشت، باید refresh token قبلی نیز جایگزین شود
- اگر refresh ناموفق بود، کاربر باید دوباره login کند

---

# 6) Logout Flow

## 6.1) توضیح مفهومی

در logout، هدف فقط بستن UI نیست.  
در logout صحیح:

- refresh token برای خروج استفاده می‌شود
- درخواست خروج به Keycloak ارسال می‌شود
- session مربوطه در Keycloak invalid می‌شود
- کلاینت باید tokenهای محلی را نیز حذف کند

---

## 6.2) Endpoint خروج

```http
POST /api/v1/auth/logout
```

---

## 6.3) Request نمونه

```json
{
  "refresh_token": "YOUR_REFRESH_TOKEN"
}
```

---

## 6.4) نتیجه مورد انتظار

پس از logout موفق:

- refresh token دیگر معتبر نیست
- کلاینت باید:
  - access token را حذف کند
  - refresh token را حذف کند
  - state مربوط به user را reset کند

---

## 6.5) نکته مهم

اگر فقط token را در frontend پاک کنی ولی logout واقعی در Keycloak انجام نشود، session مرکزی همچنان ممکن است معتبر بماند.  
پس logout درست باید هم **سمت کلاینت** و هم **سمت Identity Provider** انجام شود.

---

# 7) استخراج Tenant در معماری چندمستاجری

## 7.1) اصل معماری

Tenant از frontend دریافت نمی‌شود.

یعنی این مدل **غلط** است:

```http
X-Tenant: aurora
```

چون کاربر می‌تواند این مقدار را جعل کند.

---

## 7.2) منبع واقعی Tenant

منبع واقعی برای تعیین tenant عبارت است از:

```text
JWT claims
```

به‌طور خاص:

```json
{
  "groups": [
    "/org-aurora"
  ]
}
```

---

## 7.3) فرآیند resolve شدن tenant

Backend این مراحل را انجام می‌دهد:

1. claim مربوط به `groups` را از JWT می‌خواند
2. گروهی که با `/org-` شروع می‌شود را پیدا می‌کند
3. در جدول `organizations` جستجو می‌کند:

```text
organizations.keycloak_group_path = /org-aurora
```

4. organization واقعی را پیدا می‌کند
5. از آن لحظه به بعد همان organization مبنای تمام authorization و data isolation است

---

## 7.4) مثال

JWT:

```json
{
  "preferred_username": "ali",
  "groups": ["/org-aurora"],
  "resource_access": {
    "iso-audit-api": {
      "roles": ["editor"]
    }
  }
}
```

resolve در backend:

```text
/org-aurora -> organizations.keycloak_group_path
```

نتیجه:

```text
organization_id = tenant واقعی
organization_slug = aurora
```

---

# 8) استخراج Role از JWT

Roleها از داخل claim زیر استخراج می‌شوند:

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

## 8.1) نقش‌های اصلی تعریف‌شده

```text
system
org_admin
editor
viewer
```

---

## 8.2) معنی هر role

### system
- دسترسی سطح سیستم
- دسترسی به همه tenantها
- قابلیت مدیریت سازمان‌ها و کاربران در سطح کل پلتفرم

### org_admin
- مدیر یک سازمان مشخص
- مدیریت کاربران همان organization
- عدم دسترسی به مدیریت tenantهای دیگر

### editor
- امکان ایجاد و ویرایش داده

### viewer
- فقط مشاهده داده‌ها

---

# 9) خطاهای استاندارد و رفتار سیستم

## 9.1) بدون توکن

اگر درخواست بدون Authorization header بیاید:

```http
401 Unauthorized
```

---

## 9.2) Bearer اشتباه

اگر scheme اشتباه باشد:

```http
Authorization: Token abc
```

پاسخ:

```http
401 Unauthorized
```

---

## 9.3) توکن نامعتبر یا دستکاری‌شده

اگر signature نامعتبر باشد یا token خراب باشد:

```http
401 Unauthorized
```

---

## 9.4) توکن منقضی‌شده

اگر `exp` گذشته باشد:

```http
401 Unauthorized
```

---

## 9.5) tenant پیدا نشود

اگر JWT گروه tenant نداشته باشد یا group در دیتابیس map نشود:

```http
403 Forbidden
```

---

## 9.6) role کافی نباشد

اگر کاربر role لازم برای endpoint را نداشته باشد:

```http
403 Forbidden
```

---

# 10) مثال‌های curl

## 10.1) Login

```bash
curl -X POST http://localhost:8003/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{
    "username": "javid",
    "password": "${KEYCLOAK_PASSWORD}",
    "scope": "openid profile email"
  }'
```

---

## 10.2) فراخوانی API محافظت‌شده

```bash
curl -X GET http://localhost:8003/api/v1/secure/ping \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN"
```

---

## 10.3) Refresh token

```bash
curl -X POST http://localhost:8003/api/v1/auth/refresh \
  -H "Content-Type: application/json" \
  -d '{
    "refresh_token": "YOUR_REFRESH_TOKEN"
  }'
```

---

## 10.4) Logout

```bash
curl -X POST http://localhost:8003/api/v1/auth/logout \
  -H "Content-Type: application/json" \
  -d '{
    "refresh_token": "YOUR_REFRESH_TOKEN"
  }'
```

---

# 11) وضعیت پیاده‌سازی فعلی

این سند فرض می‌کند که در backend این قابلیت‌ها وجود دارند:

- endpoint ورود: `/api/v1/auth/login`
- endpoint نوسازی توکن: `/api/v1/auth/refresh`
- endpoint خروج: `/api/v1/auth/logout`
- endpoint تست محافظت‌شده: `/api/v1/secure/ping`
- JWT validation با JWKS
- tenant resolution از claim گروه‌ها
- role extraction از `resource_access`

---

# 12) نتیجه نهایی

در این معماری:

- احراز هویت توسط **Keycloak** انجام می‌شود
- Backend مسئول **اعتبارسنجی JWT** و **استخراج tenant و role** است
- frontend فقط token را ارسال می‌کند
- tenant هرگز از frontend trust نمی‌شود
- tenant واقعی از روی groupهای داخل JWT و جدول `organizations` resolve می‌شود
- roleها از JWT استخراج می‌شوند و برای authorization استفاده می‌شوند

این طراحی با معماری چندمستاجری تعریف‌شده برای پروژه سازگار است و پایه‌ای تمیز برای توسعه RBAC، جداسازی داده‌ها و امنیت در سطح سازمانی فراهم می‌کند.

</div>
