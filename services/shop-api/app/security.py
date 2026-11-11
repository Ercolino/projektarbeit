"""Authentifizierung (OIDC/JWT) und Autorisierung (RBAC).

- Tokens werden ausschließlich über die JWKS des Identity Providers geprüft.
- Pflicht-Claims: exp, iat, sub, iss, aud.
- Algorithmen sind auf asymmetrische Verfahren festgelegt (keine "none"/HS*-Confusion).
- Privilegierte Aktionen verlangen MFA (acr/amr-Claim).
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient

from .config import Settings, get_settings
from .privacy import pseudonymize

_bearer = HTTPBearer(auto_error=False)
MAX_TOKEN_LENGTH = 8192

ROLE_CUSTOMER = "customer"
ROLE_MODERATOR = "moderator"
ROLE_ANALYST = "analyst"
ROLE_ADMIN = "admin"


@dataclass(frozen=True)
class Principal:
    pseudonym: str
    roles: frozenset[str]
    mfa: bool


@lru_cache
def _jwks_client(url: str) -> PyJWKClient:
    return PyJWKClient(url, cache_keys=True, lifespan=300, timeout=5)


def _unauthorized() -> HTTPException:
    # Bewusst generische Meldung -> keine Hinweise für Angreifer.
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Nicht authentifiziert",
        headers={"WWW-Authenticate": "Bearer"},
    )


def _has_mfa(claims: dict) -> bool:
    amr = claims.get("amr") or []
    if isinstance(amr, str):
        amr = [amr]
    acr = str(claims.get("acr", ""))
    return bool({"otp", "mfa", "hwk", "webauthn"} & set(amr)) or acr in {"2", "mfa", "aal2", "aal3"}


def decode_token(token: str, settings: Settings) -> dict:
    if len(token) > MAX_TOKEN_LENGTH:
        raise _unauthorized()
    try:
        signing_key = _jwks_client(settings.oidc_jwks_url).get_signing_key_from_jwt(token)
        return jwt.decode(
            token,
            signing_key,
            algorithms=settings.oidc_algorithms,
            audience=settings.oidc_audience,
            issuer=settings.oidc_issuer,
            leeway=30,
            options={"require": ["exp", "iat", "sub", "iss", "aud"]},
        )
    except (jwt.PyJWTError, OSError):
        raise _unauthorized() from None


def get_current_principal(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    settings: Settings = Depends(get_settings),
) -> Principal:
    if creds is None or creds.scheme.lower() != "bearer":
        raise _unauthorized()
    claims = decode_token(creds.credentials, settings)
    roles = frozenset((claims.get("realm_access") or {}).get("roles", []))
    return Principal(
        pseudonym=pseudonymize(str(claims["sub"]), settings.pseudonym_key),
        roles=roles,
        mfa=_has_mfa(claims),
    )


def require_roles(*roles: str, mfa: bool = False) -> Callable[..., Principal]:
    """Dependency-Fabrik: verlangt mindestens eine der Rollen (+ optional MFA)."""

    def _dep(principal: Principal = Depends(get_current_principal)) -> Principal:
        if not principal.roles.intersection(roles):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Keine Berechtigung")
        if mfa and not principal.mfa:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Mehr-Faktor-Authentifizierung erforderlich")
        return principal

    return _dep

