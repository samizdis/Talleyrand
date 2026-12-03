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


GOOD_HASH = "scrypt:32768:8:1:" + "ab" * 16 + ":" + "cd" * 32


def _password_settings(**overrides):
    return Settings(_env_file=None, auth_mode="password", jwt_secret_key=SECRET, **overrides)


def test_password_mode_needs_no_google_credentials():
    s = _password_settings(
        auth_users={"sam": GOOD_HASH},
        google_client_id="",
        google_client_secret="",
        google_redirect_uri=None,
    )
    assert s.auth_users == {"sam": GOOD_HASH}


def test_password_mode_requires_an_account():
    with pytest.raises(ValueError, match="AUTH_MODE=password requires AUTH_USERS"):
        _password_settings()


def test_password_mode_rejects_a_plaintext_password():
    with pytest.raises(ValueError, match="'sam' is not a password hash") as error:
        _password_settings(auth_users={"sam": "hunter2-in-plain-text"})
    # The startup error must not print what was configured.
    assert "hunter2" not in str(error.value)


def test_password_mode_rejects_an_awkward_username():
    with pytest.raises(ValueError, match="username 'Sam Brown'"):
        _password_settings(auth_users={"Sam Brown": GOOD_HASH})


def test_auth_users_is_read_from_the_environment_as_json(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("AUTH_USERS", f'{{"sam":"{GOOD_HASH}","alex":"{GOOD_HASH}"}}')
    assert set(_password_settings().auth_users) == {"sam", "alex"}


def test_empty_auth_users_means_no_accounts(monkeypatch: pytest.MonkeyPatch):
    # What compose passes when the variable is unset; must not break other modes.
    monkeypatch.setenv("AUTH_USERS", "")
    s = Settings(_env_file=None, auth_mode="local", jwt_secret_key=SECRET)
    assert s.auth_users == {}


def test_malformed_auth_users_is_named(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("AUTH_USERS", "sam:hunter2")
    with pytest.raises(ValueError, match="AUTH_USERS must be a JSON object") as error:
        _password_settings()
    assert "hunter2" not in str(error.value)
