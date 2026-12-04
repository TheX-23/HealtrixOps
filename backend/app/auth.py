"""Server-side token authentication, configuration validation, and role-based authorization."""

import hmac
from dataclasses import dataclass
from typing import Iterable, List, Optional, Tuple
from fastapi import Depends, Header, HTTPException, status

from app.config import settings

_INSECURE_PLACEHOLDER_PREFIXES = (
    "change-me",
    "changeme",
    "healtrix-demo-",
    "test-",
)
_INSECURE_EXACT_VALUES = {"secret", "password", "admin", "token", "123456", "demo"}
_DEV_OR_TEST_ENVS = {"development", "dev", "local", "test"}


@dataclass(frozen=True)
class AuthContext:
    """Authenticated server-side caller identity and role."""

    actor: str
    role: str


def _configured_role_tokens() -> Tuple[Tuple[str, str, str], ...]:
    return (
        (settings.ADMIN_API_TOKEN.strip(), "admin", "admin"),
        (settings.OPERATOR_API_TOKEN.strip(), "operator", "operator"),
        (settings.MONITORING_API_TOKEN.strip(), "monitoring_agent", "monitoring"),
        (settings.EXECUTOR_API_TOKEN.strip(), "execution_engine", "executor"),
    )


def _is_insecure_token(token: str) -> bool:
    lowered = token.lower()
    if len(token) < 12 or lowered in _INSECURE_EXACT_VALUES:
        return True
    return any(lowered.startswith(prefix) for prefix in _INSECURE_PLACEHOLDER_PREFIXES)


def validate_auth_configuration() -> None:
    """Fail closed on missing, duplicate, or insecure role tokens."""
    if not settings.AUTH_ENABLED:
        return

    role_tokens = _configured_role_tokens()
    if not settings.ADMIN_API_TOKEN.strip():
        raise RuntimeError(
            "Authentication configuration error: ADMIN_API_TOKEN is required when AUTH_ENABLED=true."
        )

    seen: List[str] = []
    for token, _actor, _role in role_tokens:
        if not token:
            continue
        if any(hmac.compare_digest(token, existing) for existing in seen):
            raise RuntimeError(
                "Authentication configuration error: duplicate API tokens assigned to multiple roles."
            )
        seen.append(token)

    if settings.APP_ENV.strip().lower() not in _DEV_OR_TEST_ENVS:
        for token, _actor, role in role_tokens:
            if token and _is_insecure_token(token):
                raise RuntimeError(
                    f"Authentication configuration error: insecure token configured for role '{role}' outside development/test mode."
                )


def _extract_token(
    authorization: Optional[str],
    x_api_key: Optional[str],
    x_admin_token: Optional[str],
) -> Optional[str]:
    if authorization:
        scheme, _, value = authorization.strip().partition(" ")
        if scheme.lower() == "bearer" and value.strip():
            return value.strip()
    if x_api_key and x_api_key.strip():
        return x_api_key.strip()
    if x_admin_token and x_admin_token.strip():
        return x_admin_token.strip()
    return None


def resolve_token(token: str) -> Optional[AuthContext]:
    """Match a presented token against configured server-side role tokens."""
    validate_auth_configuration()
    if not token:
        return None

    for expected, actor, role in _configured_role_tokens():
        if expected and hmac.compare_digest(token, expected):
            return AuthContext(actor=actor, role=role)
    return None


def get_current_auth(
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    x_admin_token: Optional[str] = Header(default=None, alias="X-Admin-Token"),
) -> AuthContext:
    """Authenticate caller from Authorization: Bearer, X-API-Key, or X-Admin-Token."""
    try:
        validate_auth_configuration()
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    if not settings.AUTH_ENABLED:
        return AuthContext(actor="dev_unauthenticated", role="admin")

    token = _extract_token(authorization, x_api_key, x_admin_token)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    auth_ctx = resolve_token(token)
    if not auth_ctx:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return auth_ctx


def require_roles(*allowed_roles: str):
    """Dependency enforcing that the authenticated caller holds one of the allowed roles."""
    allowed: Iterable[str] = set(allowed_roles)

    def _dependency(auth: AuthContext = Depends(get_current_auth)) -> AuthContext:
        if auth.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{auth.role}' is not authorized for this operation.",
            )
        return auth

    return _dependency


require_admin = require_roles("admin")
require_operator = require_roles("admin", "operator")
require_monitoring = require_roles("admin", "monitoring")
require_monitoring_read = require_roles("admin", "operator", "monitoring")
require_executor = require_roles("admin", "executor")
