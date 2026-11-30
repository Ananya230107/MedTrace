import os
from dataclasses import dataclass
from typing import Callable

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient, PyJWKClientError


_bearer = HTTPBearer(auto_error=False)
_jwk_clients: dict[str, PyJWKClient] = {}
_recognized_roles = {
    "citizen",
    "doctor",
    "pharmacist",
    "investigator",
    "administrator",
}


@dataclass(frozen=True)
class Principal:
    subject: str
    roles: frozenset[str]


def current_principal(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> Principal:
    issuer = os.getenv("COGNITO_ISSUER_URL", "").rstrip("/")
    client_id = os.getenv("COGNITO_APP_CLIENT_ID")
    if not issuer or not client_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Cognito authentication is not configured.",
        )
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A Cognito access token is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        client = _jwk_clients.get(issuer)
        if client is None:
            client = PyJWKClient(f"{issuer}/.well-known/jwks.json")
            _jwk_clients[issuer] = client
        signing_key = client.get_signing_key_from_jwt(credentials.credentials)
        claims = jwt.decode(
            credentials.credentials,
            signing_key.key,
            algorithms=["RS256"],
            issuer=issuer,
            options={"verify_aud": False},
        )
    except PyJWKClientError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Cognito signing keys could not be verified.",
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="The Cognito access token is invalid or expired.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    if claims.get("token_use") != "access" or claims.get("client_id") != client_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A valid access token for this application is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    roles = frozenset(claims.get("cognito:groups", [])) & _recognized_roles
    if not roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The user is not assigned a MedTrace role.",
        )
    return Principal(subject=claims["sub"], roles=roles)


def require_roles(*allowed_roles: str) -> Callable:
    def role_dependency(
        principal: Principal = Depends(current_principal),
    ) -> Principal:
        if not principal.roles.intersection(allowed_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This MedTrace role is not permitted to access this resource.",
            )
        return principal

    return role_dependency


def require_access_roles(*allowed_roles: str) -> Callable:
    def access_dependency(
        request: Request,
        credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    ) -> Principal:
        from .local_auth import SESSION_COOKIE, local_auth_store

        session_token = request.cookies.get(SESSION_COOKIE)
        if not session_token:
            session_token = request.headers.get("X-MedTrace-Session")
        local_user = local_auth_store.user_for_session(session_token)
        if local_user:
            roles = frozenset({local_user["role"]})
            if not roles.intersection(allowed_roles):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="This MedTrace role is not permitted to access this resource.",
                )
            return Principal(subject=local_user["id"], roles=roles)

        principal = current_principal(credentials)
        if not principal.roles.intersection(allowed_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This MedTrace role is not permitted to access this resource.",
            )
        return principal

    return access_dependency
