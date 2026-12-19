# ISO 27001 Audit API

**Author** · [Javid Shamsi](https://github.com/javidsun)

A FastAPI backend for an audit application. This version demonstrates how Keycloak identities, client roles and organization groups determine which tenant a request may address. The audits endpoint returns the authorization decision. It does not retrieve audit records or assess compliance.

## How a request is authorized

1. The authentication routes delegate login, refresh and logout to Keycloak. The protected routes use the bearer token supplied by the caller.
2. The [JWT validator](src/iso_27001_audit/security/jwt_validator.py) selects a public key by key ID from Keycloak's JWKS and validates the RS256 signature and issuer. Audience verification is disabled in this development stack.
3. [Access control](src/iso_27001_audit/security/access_control.py) reads client roles and selects the first group with the configured organization prefix. Ordinary users must have a matching group. The API uses that group even if a different tenant is requested. The system role can select another tenant.
4. The [application lifespan](src/iso_27001_audit/main.py) initializes the authentication services and database schema. Keycloak and the application use separate PostgreSQL instances. Set `LOG_JSON=1` for structured JSON logging. The default uses the human-readable formatter.

## API

All paths below are relative to `/api/v1`.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | /health | Health check |
| POST | /auth/login | Request a token pair |
| POST | /auth/refresh | Refresh a session |
| POST | /auth/logout | End a session |
| GET | /secure/ping | Verify a bearer token and return the subject |
| GET | /secure/me | Inspect roles and tenant context |
| GET | /secure/audits | Compare the requested and effective tenant groups |

## Run locally

Use Docker Compose v2 with a fresh project and a private development machine. The stack publishes the backend on port 8003, Keycloak on loopback port 9000 and the application database on port 5433. Keep these ports off untrusted networks. Python 3.13 runs inside the images.

Create a new ignored settings file from the repository root. This command refuses to overwrite an existing file and generates four separate passwords without displaying them. It requires Python 3 on the host.

```sh
umask 077
python3 - <<'PY'
import secrets
from pathlib import Path

template = Path(".env.example").read_text().splitlines()
with open(".env", "x") as output:
    for line in template:
        if line.endswith("_PASSWORD="):
            line += secrets.token_hex(24) + "Aa1!"
        output.write(line + "\n")
PY
docker compose config --quiet
docker compose up -d --build --wait iso-audit-backend
```

Open the [health check](http://127.0.0.1:8003/api/v1/health) or [API documentation](http://127.0.0.1:8003/docs). Keycloak imports the development realm on first startup. Changing the settings file does not reset existing database accounts or reimport an existing realm. Rotate previously exposed credentials directly in the affected systems.

## Integration tests

Run against a disposable development stack. Tests provision users and groups in Keycloak. Do not point them at a shared realm.

```sh
docker compose build tests
docker compose run --rm --no-deps tests python -m pytest tests/integration -o addopts= -q --tb=no --show-capture=no
```

The 11 tests cover login, refresh, logout, rejected credentials, authenticated ping, tenant selection and access denial. Keep raw tokens, environment files and expanded Compose configuration private.

## Documentation

Start with the instructions above for the current stack. The following notes include earlier examples and design proposals.

| File | Subject |
| --- | --- |
| [JWT architecture](doc/md/jwt_validation_architecture_decision.md) | Token validation decisions |
| [Python setup](doc/md/python_venv_setup.md) | Virtual environment |
| [Keycloak notes](keycloak/keycloak_readme.md) | Local identity provider |
| [Development security](keycloak/keycloak_dev_documentation_security.md) | Development configuration |
| [9.4](keycloak/9.4_test_keylcloak.md) | Keycloak testing |
| [9.5](keycloak/9.5_role_in_token.md) | Roles in tokens |
| [9.6](keycloak/9.6-multi-tenant.md) | Tenant groups |
| [Enterprise notes](keycloak/enterprise_grad.md) | Deployment considerations |
| [Security roadmap](keycloak/futuro_security.md) | Future work |
| [Realm template](keycloak/realm/realm_dev.json) | Development realm import |
| [Keycloak Dockerfile](keycloak/Dockerfile) | Image definition |

## Copyright

Copyright © 2026 [Javid Shamsi](https://github.com/javidsun). All rights reserved.
