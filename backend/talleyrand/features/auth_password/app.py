"""
Sign-in with a username and password (AUTH_MODE=password).

For a small instance shared by a few named people: the accounts are the
entries of AUTH_USERS, each a username and a password hash (see passwords.py
for how to make one). There is no sign-up, no email and no password reset —
changing a password means changing the configuration and restarting.

Unlike the other two modes this one involves no redirect: the login page posts
the credentials here and receives its tokens in the response, the same pair
POST /auth/token hands out after a Google or local sign-in.
"""

import asyncio
from math import ceil

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from talleyrand.core.config import settings
from talleyrand.features.auth_jwt import service as jwt_service
from talleyrand.features.auth_jwt.router import TokenResponse
from talleyrand.features.auth_password import passwords
from talleyrand.features.rate_limit.service import SlidingWindowRateLimiter
from talleyrand.models.user import User

router = APIRouter(prefix="/auth/password", tags=["auth_password"])

# Every case is stored under its owner's email, so each account needs one. It
# is derived from the username and never used to send mail.
ACCOUNT_EMAIL_DOMAIN = "talleyrand.internal"

# Guessing is bounded twice: per username, so one account cannot be hammered,
# and overall, so spraying many usernames cannot keep the CPU busy hashing.
# Every attempt counts, successful or not.
ATTEMPT_WINDOW_SECONDS = 300.0
MAX_ATTEMPTS_PER_USERNAME = 10
MAX_ATTEMPTS_OVERALL = 60

_attempts = SlidingWindowRateLimiter(window_seconds=ATTEMPT_WINDOW_SECONDS)

# What an unknown username is checked against, so that a wrong username costs
# the same time as a wrong password and the two cannot be told apart.
_DECOY_HASH = passwords.hash_password("no account has this password")

WRONG_CREDENTIALS = "Wrong username or password."


class PasswordLoginRequest(BaseModel):
    username: str = Field(max_length=64)
    password: str = Field(max_length=1024)


def user_for(username: str) -> User:
    """The account a configured username signs in to."""
    return User(id=username, email=f"{username}@{ACCOUNT_EMAIL_DOMAIN}", name=username)


def _check_attempt_budget(username: str) -> None:
    retry_after = _attempts.try_acquire("*", MAX_ATTEMPTS_OVERALL)
    if retry_after is None:
        retry_after = _attempts.try_acquire(f"user:{username}", MAX_ATTEMPTS_PER_USERNAME)
    if retry_after is not None:
        seconds = max(1, ceil(retry_after))
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many sign-in attempts. Try again in {ceil(seconds / 60)} min.",
            headers={"Retry-After": str(seconds)},
        )


@router.post("/login", response_model=TokenResponse)
async def login(request: PasswordLoginRequest):
    """Check a username and password and issue the session's tokens."""
    # Belt and braces: main.py only mounts this router in password mode.
    if settings.auth_mode != "password":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not Found")

    username = request.username.strip().lower()
    _check_attempt_budget(username)

    stored = settings.auth_users.get(username)
    # scrypt is deliberately slow; keep it off the event loop so a sign-in
    # does not stall everyone's answer streams.
    matches = await asyncio.to_thread(
        passwords.verify_password, request.password, stored or _DECOY_HASH
    )
    if stored is None or not matches:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=WRONG_CREDENTIALS)

    user = user_for(username)
    return TokenResponse(
        access_token=jwt_service.create_access_token(user),
        refresh_token=jwt_service.create_refresh_token(user),
    )
