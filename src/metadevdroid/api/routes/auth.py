from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Security, status
from fastapi.security import OAuth2PasswordRequestForm

from metadevdroid.api.auth import SCOPES, create_access_token, get_current_user
from metadevdroid.api.models import TokenResponse, UserRead
from metadevdroid.api.settings import Settings

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/token", response_model=TokenResponse)
async def token(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    settings: Annotated[Settings, Depends(lambda: Settings())],
) -> TokenResponse:
    if form.username != settings.admin_username or form.password != settings.admin_password:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    requested_scopes = [s for s in (form.scopes or []) if s in SCOPES]
    access_token, expires_in = create_access_token(
        subject=form.username,
        scopes=requested_scopes,
        settings=settings,
    )

    return TokenResponse(
        access_token=access_token,
        expires_in=expires_in,
        scope=" ".join(requested_scopes),
    )


@router.get("/me", response_model=UserRead)
async def me(user: Annotated[dict, Security(get_current_user)]) -> UserRead:
    return UserRead(username=user["username"], scopes=user["scopes"])
