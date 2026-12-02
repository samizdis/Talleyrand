import pytest

from talleyrand.core.config import Settings

SECRET = "test-only-signing-key-never-use-this-anywhere-real"


def test_google_mode_names_missing_credentials():
    with pytest.raises(ValueError, match="GOOGLE_CLIENT_SECRET, GOOGLE_REDIRECT_URI"):
        Settings(
            _env_file=None,
            jwt_secret_key=SECRET,
            google_client_id="id",
            google_client_secret="",
            google_redirect_uri=None,
        )


def test_local_mode_needs_no_google_credentials():
    s = Settings(
        _env_file=None,
        auth_mode="local",
        jwt_secret_key=SECRET,
        google_client_id="",
        google_client_secret="",
        google_redirect_uri=None,
    )
    assert s.auth_mode == "local"
    assert s.local_user_email == "local@talleyrand.internal"


def test_local_mode_still_requires_a_real_secret():
    with pytest.raises(ValueError, match="jwt_secret_key"):
        Settings(_env_file=None, auth_mode="local", jwt_secret_key="short")
