"""Auth0 JWT verification — structured to be a drop-in once real Auth0
credentials are configured.

Until then (``settings.auth_stub_mode`` is True, the default), this module
skips real JWT verification and returns a mock set of claims so the rest of
the app (routers, get_or_create current user, etc.) can be built and tested
against the final shape of the integration.

To go live with real Auth0:
1. Create an Auth0 tenant + API (audience) + application.
2. Set AUTH0_DOMAIN / AUTH0_AUDIENCE (and AUTH_STUB_MODE=false) in the
   environment.
3. Nothing else needs to change: ``get_current_user`` already fetches the
   JWKS from ``https://{AUTH0_DOMAIN}/.well-known/jwks.json``, verifies the
   token's signature/issuer/audience, and extracts the ``sub``/``email``
   claims used to look up or create the local ``User`` row.
"""
from functools import lru_cache

import httpx
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import jwt
from sqlalchemy.orm import Session

from app.config import settings
from app.crud import normalize_username_candidate, unique_username
from app.database import get_db
from app.models import User, UserRole

bearer_scheme = HTTPBearer(auto_error=False)

# Namespaced custom claim Auth0 is expected to populate (via an Action/Rule)
# once a real tenant is configured. See docs/AUTH0_SETUP.md.
ROLE_CLAIM = "https://pizza-tracker/roles"

# Mock claims used when AUTH_STUB_MODE is enabled (no real Auth0 tenant yet).
STUB_CLAIMS = {
    "sub": "auth0|stub-user-0001",
    "email": "stub.user@example.com",
    "username": "stub_user",
}


@lru_cache
def _get_jwks() -> dict:
    """Fetch (and cache) the Auth0 tenant's JSON Web Key Set."""
    url = f"https://{settings.auth0_domain}/.well-known/jwks.json"
    response = httpx.get(url, timeout=5.0)
    response.raise_for_status()
    return response.json()


def _verify_token(token: str) -> dict:
    """Verify a real Auth0-issued JWT and return its claims."""
    try:
        jwks = _get_jwks()
        unverified_header = jwt.get_unverified_header(token)
        rsa_key = {}
        for key in jwks.get("keys", []):
            if key.get("kid") == unverified_header.get("kid"):
                rsa_key = {
                    "kty": key["kty"],
                    "kid": key["kid"],
                    "use": key["use"],
                    "n": key["n"],
                    "e": key["e"],
                }
        if not rsa_key:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Unable to find appropriate JWKS key",
            )
        claims = jwt.decode(
            token,
            rsa_key,
            algorithms=["RS256"],
            audience=settings.auth0_audience,
            issuer=f"https://{settings.auth0_domain}/",
        )
        return claims
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001 - surface as 401
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token: {exc}",
        ) from exc


def get_current_claims(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> dict:
    """Return the verified JWT claims (or stub claims in AUTH_STUB_MODE)."""
    if settings.auth_stub_mode:
        return STUB_CLAIMS
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token",
        )
    return _verify_token(credentials.credentials)


def get_or_create_current_user(
    claims: dict = Depends(get_current_claims),
    db: Session = Depends(get_db),
) -> User:
    """Resolve the DB ``User`` row for the current request, creating it on
    first sight (e.g. a brand new Auth0 login).

    The access token verified here usually only carries `sub` (no
    email/name/nickname claims), so the username/email created here are
    placeholders; routers.me.sync_profile immediately upgrades them once
    the frontend posts the Auth0 ID-token-derived profile right after
    login (see docs/AUTH0_SETUP.md)."""
    sub = claims["sub"]
    user = db.query(User).filter(User.auth0_sub == sub).one_or_none()
    if user is not None:
        if user.deleted_at is not None:
            # Account deletion ("right to be forgotten" — Phase 7):
            # auth0_sub is deliberately left intact at deletion time (see
            # app.crud.anonymize_and_delete_user) so a repeat login with
            # the same Auth0 identity is recognized and rejected here,
            # rather than silently creating a brand new account.
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="This account has been deleted",
            )
        return user

    email = claims.get("email", f"{sub}@example.com")
    raw_username = claims.get("username") or email.split("@")[0]
    username = unique_username(db, normalize_username_candidate(raw_username))

    user = User(auth0_sub=sub, username=username, email=email)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _resolve_effective_role(claims: dict, db_role: UserRole) -> UserRole:
    """Hybrid RBAC: an Auth0 custom role claim (once a real tenant populates
    it via an Action/Rule) takes precedence; otherwise fall back to the
    `users.role` DB column. This keeps authorization fully functional while
    Auth0 is still in stub mode / the claim is absent from the token."""
    raw_roles = claims.get(ROLE_CLAIM)
    if raw_roles:
        if isinstance(raw_roles, str):
            raw_roles = [raw_roles]
        for candidate in raw_roles:
            try:
                return UserRole(candidate)
            except ValueError:
                continue
    return db_role


def get_effective_role(
    claims: dict = Depends(get_current_claims),
    current_user: User = Depends(get_or_create_current_user),
) -> UserRole:
    """The role to authorize against for this request (see
    `_resolve_effective_role`). Does not mutate the DB user row."""
    return _resolve_effective_role(claims, current_user.role)


def require_role(*roles: UserRole):
    """FastAPI dependency factory: 403s unless the caller's effective role
    is one of ``roles``. Usage: ``Depends(require_role(UserRole.admin))``."""
    allowed = set(roles)

    def _dependency(
        current_user: User = Depends(get_or_create_current_user),
        effective_role: UserRole = Depends(get_effective_role),
    ) -> User:
        if effective_role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient role for this action",
            )
        return current_user

    return _dependency


# Convenience dependency for "moderator or admin" checks, used by most
# moderation/edit endpoints.
require_moderator = require_role(UserRole.moderator, UserRole.admin)
require_admin = require_role(UserRole.admin)
