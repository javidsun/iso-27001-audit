from contextlib import asynccontextmanager

from fastapi import FastAPI

from iso_27001_audit.adapters.keycloak.client import KeycloakClient
from iso_27001_audit.api.v1.router_wrapper import router as v1_router
from iso_27001_audit.config.setting import SettingsProvider
from iso_27001_audit.db.gateway import SqlAlchemyDatabaseGateway
from iso_27001_audit.logger.logger_wrapper import LoggerWrapper
from iso_27001_audit.security.access_control import AccessControl
from iso_27001_audit.security.jwks import JwksProvider
from iso_27001_audit.security.jwt_validator import JWTValidator
from iso_27001_audit.services.auth_service import AuthService
from iso_27001_audit.utils.logger.setup import setup_logging


setup_logging()
log = LoggerWrapper(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    settings_provider = SettingsProvider()
    settings = settings_provider.get_settings()

    log.info("Loading application settings completed")

    jwks_provider = JwksProvider(
        jwks_url=str(settings["jwks_url"]),
        timeout_seconds=10.0,
        cache_ttl_seconds=300,
    )
    log.info("JWKS provider initialized successfully")

    jwt_validator = JWTValidator(
        issuer=str(settings["issuer"]),
        client_id=str(settings["expected_audience"]),
        jwks_provider=jwks_provider,
        verify_aud=bool(settings["verify_aud"]),
        leeway_seconds=30,
    )
    log.info("JWT validator initialized successfully")

    access_control = AccessControl(
        client_id=str(settings["keycloak_client_id"]),
        required_group_prefix=str(settings["tenant_group_prefix"]),
    )
    log.info("Access control initialized successfully")

    auth_service = AuthService(
        keycloak_client=KeycloakClient(
            token_url=str(settings["keycloak_token_url"]),
            logout_url=str(settings["keycloak_logout_url"]),
            client_id=str(settings["keycloak_client_id"]),
            client_secret=str(settings["keycloak_client_secret"]),
            timeout_seconds=10.0,
        )
    )
    log.info("Auth service initialized successfully")

    db_gateway = SqlAlchemyDatabaseGateway(
        database_url=str(settings["database_url"]),
        echo=False,
    )
    db_gateway.create_schema()
    log.info("Database schema ensured successfully")

    app.state.jwks_provider = jwks_provider
    app.state.jwt_validator = jwt_validator
    app.state.access_control = access_control
    app.state.auth_service = auth_service
    app.state.db_gateway = db_gateway

    log.info("Application startup completed")

    try:
        yield
    except Exception:
        log.exception("Unexpected failure during application lifespan")
        raise
    finally:
        log.info("Application shutdown started")
        db_gateway.dispose()
        log.info("Database gateway disposed successfully")
        log.info("Application shutdown completed")


app = FastAPI(
    title="iso-27001-audit",
    lifespan=lifespan,
)

app.include_router(v1_router, prefix="/api/v1")