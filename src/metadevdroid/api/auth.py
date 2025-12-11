from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Annotated, Any

import jwt
from fastapi import Depends, HTTPException, Security
from fastapi.security import OAuth2PasswordBearer, SecurityScopes
from pydantic import BaseModel

from metadevdroid.api.settings import Settings


SCOPES: dict[str, str] = {
    "projects:read": "Read projects",
    "projects:write": "Create/update/delete projects",
    "pipelines:run": "Run pipelines",
    "pipelines:read": "Read pipeline runs",
}


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token", scopes=SCOPES)


class TokenPayload(BaseModel):
    sub: str
    scopes: list[str] = []
    exp: int


def create_access_token(*, subject: str, scopes: list[str], settings: Settings) -> tuple[str, int]:
    expires_in = int(settings.jwt_access_token_expire_minutes * 60)
    expire_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)

    payload: dict[str, Any] = {
        "sub": subject,
        "scopes": scopes,
        "exp": int(expire_at.timestamp()),
    }

    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, expires_in


def _unauthorized(detail: str, authenticate_value: str) -> HTTPException:
    return HTTPException(
        status_code=401,
        detail=detail,
        headers={"WWW-Authenticate": authenticate_value},
    )


def _forbidden(detail: str, authenticate_value: str) -> HTTPException:
    return HTTPException(
        status_code=403,
        detail=detail,
        headers={"WWW-Authenticate": authenticate_value},
    )


async def get_current_user(
    security_scopes: SecurityScopes,
    token: Annotated[str, Depends(oauth2_scheme)],
    settings: Annotated[Settings, Depends(lambda: Settings())],
) -> dict[str, Any]:
    authenticate_value = "Bearer"
    if security_scopes.scopes:
        authenticate_value = f'Bearer scope="{" ".join(security_scopes.scopes)}"'

    try:
        decoded = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "sub"]},
        )
        payload = TokenPayload.model_validate(decoded)
    except jwt.ExpiredSignatureError as exc:
        raise _unauthorized("Token expired", authenticate_value) from exc
    except jwt.InvalidTokenError as exc:
        raise _unauthorized("Could not validate credentials", authenticate_value) from exc

    token_scopes = set(payload.scopes)
    for scope in security_scopes.scopes:
        if scope not in token_scopes:
            raise _forbidden("Not enough permissions", authenticate_value)

    return {"username": payload.sub, "scopes": payload.scopes}


def require_scopes(scopes: list[str]):
    async def _dep(user: Annotated[dict[str, Any], Security(get_current_user, scopes=scopes)]):
        return user

    return _dep
