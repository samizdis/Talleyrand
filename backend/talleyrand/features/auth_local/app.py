"""
Sign-in for a self-hosted, single-account instance (AUTH_MODE=local).

There is no identity check at all: whoever can reach this endpoint is handed
the one local account. That is the point — a private instance on one machine
needs no accounts — and also why the router is only mounted in local mode and
why such an instance must not be reachable from the open internet.

The flow after this point is the one Google sign-in uses: the browser is sent
back to the app with a one-time code that it exchanges for its tokens. The
frontend therefore needs nothing new beyond knowing which endpoint to visit.
"""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from pydantic import HttpUrl

from talleyrand.core.config import settings
from talleyrand.features.auth_jwt import service as jwt_service
from talleyrand.models.user import User

router = APIRouter(prefix="/auth/local", tags=["auth_local"])

LOCAL_USER_ID = "local"


def local_user() -> User:
    """The single account every local-mode session belongs to."""
    return User(id=LOCAL_USER_ID, email=settings.local_user_email, name=settings.local_user_name)


@router.get("/login")
async def login(
    next_url: Annotated[HttpUrl, Query(description="App URL to land on, with the auth code")],
):
    """Issue a session for the local account and return to the app."""
    # Belt and braces: main.py only mounts this router in local mode.
    if settings.auth_mode != "local":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not Found")
    if not jwt_service.is_allowed_next_url(next_url):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid redirect URL: {next_url}"
        )

    auth_code = jwt_service.create_auth_code(local_user())
    return RedirectResponse(url=jwt_service.with_auth_code(next_url, auth_code))
