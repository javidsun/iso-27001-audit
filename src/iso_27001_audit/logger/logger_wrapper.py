import logging
from typing import Any


class LoggerWrapper:
    """
    Lightweight wrapper around Python's built-in logger.

    Why this wrapper exists:
    - provide a simpler and more consistent internal API
    - reduce direct dependency on the external logging library
    - make usage easier for the team
    - offer project-specific helpers like audit logging

    Example:
        ```python
        from iso_27001_audit.logger.logger_wrapper import LoggerWrapper

        log = LoggerWrapper(__name__)
        log.info("Application started")
        ```
    """

    def __init__(self, module_name: str) -> None:
        """
        Create a logger wrapper for the given module.

        Args:
            module_name: Usually `__name__`, so logs clearly show
                which module emitted the message.

        Example:
            ```python
            log = LoggerWrapper(__name__)
            ```
        """
        self._logger = logging.getLogger(module_name)

    @property
    def raw(self) -> logging.Logger:
        """
        Return the underlying native `logging.Logger`.

        Use this only if you really need direct access to the raw logger.
        In normal project code, prefer using wrapper methods like
        `debug`, `info`, `warning`, `error`, `exception`, and `audit`.

        Returns:
            The original `logging.Logger` instance.

        Example:
            ```python
            log = LoggerWrapper(__name__)
            native_logger = log.raw
            native_logger.info("Using raw logger directly")
            ```
        """
        return self._logger

    def debug(self, message: str, *args: object) -> None:
        """
        Log a debug message.

        Use this for low-level technical details useful during development
        or debugging, but usually not important in normal production flow.

        Args:
            message: Log message with optional `%s` placeholders.
            *args: Values used to format the message.

        Example:
            ```python
            log = LoggerWrapper(__name__)
            claims = {"sub": "123", "tenant": "aurora"}
            log.debug("Decoded JWT claims=%s", claims)
            ```
        """
        self._logger.debug(message, *args)

    def info(self, message: str, *args: object) -> None:
        """
        Log an informational message.

        Use this for normal and expected application events.

        Good examples:
        - application startup completed
        - request handled successfully
        - entity created correctly
        - configuration loaded

        Args:
            message: Log message with optional `%s` placeholders.
            *args: Values used to format the message.

        Example:
            ```python
            log = LoggerWrapper(__name__)
            log.info("Application startup completed")
            log.info("Audit created for tenant=%s", "aurora")
            ```
        """
        self._logger.info(message, *args)

    def warning(self, message: str, *args: object) -> None:
        """
        Log a warning message.

        Use this when something is unusual or suspicious, but the system
        is still working and the condition is expected or recoverable.

        Good examples:
        - invalid login attempt
        - tenant not found for a given group
        - fallback behavior activated
        - external service timeout but retry is available

        Args:
            message: Log message with optional `%s` placeholders.
            *args: Values used to format the message.

        Example:
            ```python
            log = LoggerWrapper(__name__)
            username = "javid"
            log.warning("Invalid login attempt for username=%s", username)
            ```
        """
        self._logger.warning(message, *args)

    def error(self, message: str, *args: object) -> None:
        """
        Log an error message without traceback.

        Use this when an operation failed, but:
        - the failure is already understood
        - traceback is not necessary
        - the problem is expected or already handled

        Good examples:
        - Keycloak returned an invalid response
        - external API returned HTTP 503
        - a known business operation failed

        Do NOT use this inside `except` if you need full traceback.
        In that case, prefer `exception()`.

        Args:
            message: Log message with optional `%s` placeholders.
            *args: Values used to format the message.

        Example:
            ```python
            log = LoggerWrapper(__name__)
            status_code = 503
            log.error("Keycloak token endpoint returned status=%s", status_code)
            ```
        """
        self._logger.error(message, *args)

    def exception(self, message: str, *args: object) -> None:
        """
        Log an exception message with full traceback.

        Use this ONLY inside an `except` block.

        This is the correct choice when:
        - the failure is unexpected
        - you need stack trace for debugging
        - the error comes from a bug, crash, or unhandled integration issue

        Args:
            message: Log message with optional `%s` placeholders.
            *args: Values used to format the message.

        Example:
            ```python
            log = LoggerWrapper(__name__)

            try:
                result = 10 / 0
            except Exception:
                log.exception("Unexpected failure while processing request")
            ```
        """
        self._logger.exception(message, *args)

    def audit(
        self,
        action: str,
        subject: str,
        details: dict[str, object] | None = None,
    ) -> None:
        """
        Log an audit event.

        Use this for security-sensitive or compliance-relevant business events,
        especially in ISO-27001 style audit trails.

        Good examples:
        - user login
        - user logout
        - audit created
        - policy updated
        - tenant switched
        - role assigned

        Args:
            action: The name of the action performed.
            subject: The main subject of the action.
            details: Optional structured details.

        Example:
            ```python
            log = LoggerWrapper(__name__)
            log.audit(
                action="USER_LOGIN",
                subject="user:javid",
                details={"ip": "127.0.0.1", "tenant": "aurora"},
            )
            ```
        """
        payload: dict[str, object] = {
            "action": action,
            "subject": subject,
            "details": details or {},
        }
        self._logger.info("AUDIT %s", payload)

    def security_warning(
        self,
        event: str,
        details: dict[str, object] | None = None,
    ) -> None:
        """
        Log a security-related warning event.

        Use this for suspicious but not necessarily fatal security situations.

        Good examples:
        - repeated failed login attempts
        - missing tenant group in JWT
        - invalid CSRF token
        - replay suspicion
        - malformed authorization header

        Args:
            event: Name of the security event.
            details: Optional structured details.

        Example:
            ```python
            log = LoggerWrapper(__name__)
            log.security_warning(
                event="INVALID_CSRF_TOKEN",
                details={"path": "/api/v1/auth/logout", "ip": "127.0.0.1"},
            )
            ```
        """
        payload: dict[str, object] = {
            "event": event,
            "details": details or {},
        }
        self._logger.warning("SECURITY %s", payload)

    def external_service_error(
        self,
        service_name: str,
        reason: str,
        details: dict[str, object] | None = None,
    ) -> None:
        """
        Log a failure related to an external service.

        Use this when an integration with a third-party or external system
        fails in a known way.

        Good examples:
        - Keycloak unavailable
        - database connection refused
        - external REST API returned 500
        - timeout calling remote service

        Args:
            service_name: Name of the external dependency.
            reason: Short explanation of the failure.
            details: Optional structured details.

        Example:
            ```python
            log = LoggerWrapper(__name__)
            log.external_service_error(
                service_name="keycloak",
                reason="Token endpoint unreachable",
                details={"timeout_seconds": 10},
            )
            ```
        """
        payload: dict[str, object] = {
            "service": service_name,
            "reason": reason,
            "details": details or {},
        }
        self._logger.error("EXTERNAL_SERVICE_FAILURE %s", payload)