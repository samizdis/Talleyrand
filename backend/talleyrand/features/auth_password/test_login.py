import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from talleyrand.core.config import settings
from talleyrand.features.auth_jwt import service as jwt_service
from talleyrand.features.auth_jwt.router import router as auth_jwt_router
from talleyrand.features.rate_limit.service import SlidingWindowRateLimiter

from . import app as password_app
from . import passwords

app = FastAPI()
app.include_router(password_app.router)
app.include_router(auth_jwt_router)
client = TestClient(app)

SAM_PASSWORD = "sam's long password"
ALEX_PASSWORD = "alex's long password"


@pytest.fixture(scope="module")
def accounts() -> dict[str, str]:
    return {
        "sam": passwords.hash_password(SAM_PASSWORD),
        "alex": passwords.hash_password(ALEX_PASSWORD),
    }


@pytest.fixture
def password_mode(monkeypatch: pytest.MonkeyPatch, accounts: dict[str, str]):
    monkeypatch.setattr(settings, "auth_mode", "password")
    monkeypatch.setattr(settings, "auth_users", accounts)
    # A fresh attempt budget per test, so one test's failures cannot lock out the next.
    monkeypatch.setattr(
        password_app,
        "_attempts",
        SlidingWindowRateLimiter(window_seconds=password_app.ATTEMPT_WINDOW_SECONDS),
    )


def login(username: str, password: str):
    return client.post("/auth/password/login", json={"username": username, "password": password})


def test_login_is_absent_outside_password_mode(monkeypatch: pytest.MonkeyPatch, accounts):
    assert settings.auth_mode == "google"
    monkeypatch.setattr(settings, "auth_users", accounts)
    assert login("sam", SAM_PASSWORD).status_code == 404


def test_login_issues_tokens_for_the_named_account(password_mode):
    response = login("sam", SAM_PASSWORD)
    assert response.status_code == 200
    tokens = response.json()

    user = jwt_service.verify_token(tokens["access_token"], token_type="access")
    assert (user.id, user.email, user.name) == ("sam", "sam@talleyrand.internal", "sam")

    # The tokens work like any other session's: /auth/me accepts the access
    # token and /auth/refresh the refresh token.
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == "sam@talleyrand.internal"
    refreshed = client.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refreshed.status_code == 200


def test_each_account_gets_its_own_identity(password_mode):
    sam = jwt_service.verify_token(login("sam", SAM_PASSWORD).json()["access_token"])
    alex = jwt_service.verify_token(login("alex", ALEX_PASSWORD).json()["access_token"])
    assert sam.email != alex.email


def test_removing_an_account_ends_its_sessions(password_mode, monkeypatch, accounts):
    tokens = login("alex", ALEX_PASSWORD).json()
    bearer = {"Authorization": f"Bearer {tokens['access_token']}"}
    assert client.get("/auth/me", headers=bearer).status_code == 200

    monkeypatch.setattr(settings, "auth_users", {"sam": accounts["sam"]})

    assert client.get("/auth/me", headers=bearer).status_code == 401
    refreshed = client.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refreshed.status_code == 401
    with pytest.raises(jwt_service.InvalidTokenError):
        jwt_service.verify_stream_ticket(
            jwt_service.create_stream_ticket(password_app.user_for("alex"), "case-1"), "case-1"
        )


def test_username_is_matched_ignoring_case_and_padding(password_mode):
    assert login("  Sam ", SAM_PASSWORD).status_code == 200


def test_wrong_password_and_unknown_username_look_the_same(password_mode):
    wrong_password = login("sam", ALEX_PASSWORD)
    unknown_user = login("nobody", SAM_PASSWORD)
    assert wrong_password.status_code == unknown_user.status_code == 401
    assert wrong_password.json() == unknown_user.json()
    assert "access_token" not in wrong_password.json()


def test_repeated_attempts_on_one_username_are_cut_off(password_mode):
    for _ in range(password_app.MAX_ATTEMPTS_PER_USERNAME):
        assert login("sam", "a wrong password").status_code == 401

    # Even the right password is refused once the budget is spent...
    locked = login("sam", SAM_PASSWORD)
    assert locked.status_code == 429
    assert int(locked.headers["Retry-After"]) > 0
    # ...while the other account is unaffected.
    assert login("alex", ALEX_PASSWORD).status_code == 200


def test_attempts_across_many_usernames_are_cut_off(password_mode, monkeypatch):
    monkeypatch.setattr(password_app, "MAX_ATTEMPTS_OVERALL", 3)
    for n in range(3):
        assert login(f"guess{n}", "a wrong password").status_code == 401
    assert login("sam", SAM_PASSWORD).status_code == 429


def test_login_requires_both_fields(password_mode):
    assert client.post("/auth/password/login", json={"username": "sam"}).status_code == 422
