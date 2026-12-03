from urllib.parse import parse_qs, urlparse

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from talleyrand.core.config import settings
from talleyrand.features.auth_jwt import service as jwt_service
from talleyrand.features.auth_jwt.router import router as auth_jwt_router

from .app import LOCAL_USER_ID, router

app = FastAPI()
app.include_router(router)
app.include_router(auth_jwt_router)
client = TestClient(app)


@pytest.fixture
def local_mode(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "auth_mode", "local")


def test_login_is_absent_in_google_mode():
    assert settings.auth_mode == "google"
    response = client.get(
        "/auth/local/login?next_url=http://localhost:3000/research", follow_redirects=False
    )
    assert response.status_code == 404


def test_login_redirects_with_code_for_local_account(local_mode):
    response = client.get(
        "/auth/local/login?next_url=http://localhost:3000/research?x=1", follow_redirects=False
    )
    assert response.status_code == 307

    location = urlparse(response.headers["location"])
    assert (location.scheme, location.netloc, location.path) == (
        "http",
        "localhost:3000",
        "/research",
    )
    query = parse_qs(location.query)
    assert query["x"] == ["1"]
    (code,) = query["code"]

    # The code exchanges for tokens naming the configured local account, like
    # the one Google sign-in issues.
    exchange = client.post("/auth/token", json={"code": code})
    assert exchange.status_code == 200
    user = jwt_service.verify_token(exchange.json()["access_token"], token_type="access")
    assert user.id == LOCAL_USER_ID
    assert user.email == settings.local_user_email
    assert user.name == settings.local_user_name


def test_login_rejects_foreign_next_url(local_mode):
    response = client.get(
        "/auth/local/login?next_url=http://evil.example/steal", follow_redirects=False
    )
    assert response.status_code == 400
    assert "location" not in response.headers


def test_login_requires_next_url(local_mode):
    response = client.get("/auth/local/login", follow_redirects=False)
    assert response.status_code == 422
