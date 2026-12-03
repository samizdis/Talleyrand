"""
Configuration settings for the Talleyrand backend.
Should be split in the future, so that each app registers its own settings.
"""

import json
import re
from typing import Annotated, Any, Literal

from pydantic import AnyUrl, EmailStr, Field, HttpUrl, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

from talleyrand.features.auth_password import passwords

# Usernames become part of each account's storage key, so keep them plain.
USERNAME_PATTERN = re.compile(r"[a-z0-9][a-z0-9._-]{0,31}")


class Settings(BaseSettings):
    """
    Settings configuration for the Talleyrand backend.

    Configuration is loaded from environment variables and .env file.
    Environment variables take precedence over .env file values.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        # A startup error names the setting that is wrong; it must not also
        # print the values, which include the signing key and password hashes.
        hide_input_in_errors=True,
    )

    # JWT Settings
    jwt_secret_key: str = Field(
        ...,
        description=(
            "Secret key used for signing JWT tokens. "
            "Must be a unique random value per deployment, generated with `openssl rand -hex 32`."
        ),
        min_length=32,
    )
    jwt_algorithm: str = Field(
        default="HS256",
        description="Algorithm used for JWT encoding/decoding",
    )
    jwt_access_token_expire_minutes: int = Field(
        default=1440,
        description="Expiration time for JWT access tokens in minutes",
    )
    jwt_refresh_token_expire_days: int = Field(
        default=7,
        description="Expiration time for JWT refresh tokens in days",
    )

    # Who may sign in, and how.
    #   google — Google OAuth; the hosted service. Anyone with a Google account
    #            (optionally restricted by the email whitelist) gets their own
    #            workspace.
    #   local  — no sign-in at all: one fixed account, handed out to whoever can
    #            reach the server. Only for a self-hosted instance that is not
    #            exposed beyond the machine (or trusted network) running it.
    #   password — a fixed set of accounts, each a username and password
    #            listed in AUTH_USERS. For a small instance shared by a few
    #            named people; each gets their own workspace.
    auth_mode: Literal["google", "local", "password"] = Field(
        default="google",
        description=(
            "Authentication mode: 'google' (OAuth), 'local' (single account, no sign-in) "
            "or 'password' (the accounts in AUTH_USERS)"
        ),
    )

    # The accounts that exist when auth_mode is "password": a JSON object of
    # username -> password hash, e.g. {"sam":"scrypt:...","alex":"scrypt:..."}.
    # Make a hash with `python3 -m talleyrand.features.auth_password.passwords`.
    # Each account's cases are stored under <username>@talleyrand.internal, so
    # renaming an account starts it an empty workspace. NoDecode: parsed below,
    # so that an empty value (what compose passes when unset) means "none".
    auth_users: Annotated[dict[str, str], NoDecode] = Field(
        default_factory=dict,
        description="Accounts for password mode: JSON object of username to password hash",
    )

    # Google OAuth Settings — required when auth_mode is "google", ignored otherwise
    google_client_id: str = Field(default="", description="Google OAuth client ID")
    google_client_secret: str = Field(default="", description="Google OAuth client secret")
    google_redirect_uri: HttpUrl | None = Field(
        default=None,
        description="Redirect URI for Google OAuth callbacks",
    )
    google_token_url: HttpUrl = Field(
        default=HttpUrl("https://oauth2.googleapis.com/token"),
        description="URL to obtain Google OAuth tokens",
    )
    google_userinfo_url: HttpUrl = Field(
        default=HttpUrl("https://www.googleapis.com/oauth2/v2/userinfo"),
        description="URL to fetch user info from Google",
    )
    auth_failure_redirect: HttpUrl = Field(
        default=HttpUrl("http://localhost:3000/auth/failure"),
        description="Frontend URL to redirect after successful authentication",
    )

    # CORS Settings
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
        ],
        description="List of allowed CORS origins",
    )

    email_whitelist_enabled: bool = Field(
        default=False,
        description="Whether to enable email whitelist checking",
    )

    email_whitelist: list[EmailStr] = Field(
        default_factory=lambda: [
            "example@example.com",
        ],
        description="List of allowed emails",
    )

    # The one account that exists when auth_mode is "local". The email is the
    # key every case is stored under, so changing it later starts an empty
    # workspace (the old one stays in the database under the old email).
    local_user_email: EmailStr = Field(
        default="local@talleyrand.internal",
        description="Email (and storage key) of the single local-mode account",
    )
    local_user_name: str = Field(
        default="Local user",
        description="Display name of the single local-mode account",
    )

    # Cookie Settings (used for oauth_state cookie only)
    cookie_secure: bool = Field(
        default=True,
        description="Whether cookies should be marked as secure",
    )

    mongodb_url: AnyUrl = Field(
        description="MongoDB connection URL",
        default_factory=lambda: AnyUrl("mongodb://localhost"),
    )
    mongodb_database: str = Field(
        default="talleyrand",
        description="Name of the MongoDB database",
    )
    logging_level: str = Field(
        default="INFO",
        description="Logging level for the application",
    )

    query_chunk_size: int = Field(
        default=100,
        description="Chunk size for buffering the LLM responses before frontend delivery",
    )
    stream_idle_timeout_seconds: float = Field(
        default=1000.0,
        description=(
            "Max seconds a generation may wait for the next streamed token before the job is "
            "treated as stalled and failed. Bounds the idle gap (reset on every token), not the "
            "total duration, so long reasoning/web-search pauses are tolerated but a hung "
            "provider stream cannot freeze the job forever."
        ),
    )

    frontend_dist: str = Field(
        default="",
        description=(
            "Directory holding the frontend build, for serving the whole app from one "
            "process (talleyrand.site). Unused when the frontend is hosted separately."
        ),
    )

    log_llm_requests: bool = Field(
        default=False,
        description="Log full LLM responses to console",
    )

    @field_validator("auth_users", mode="before")
    @classmethod
    def _parse_auth_users(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        if not value.strip():
            return {}
        try:
            return json.loads(value)
        except json.JSONDecodeError as exc:
            raise ValueError('AUTH_USERS must be a JSON object, e.g. {"sam":"scrypt:..."}') from exc

    @model_validator(mode="after")
    def _require_accounts_in_password_mode(self) -> "Settings":
        """
        Password mode with no usable account is an instance nobody can enter;
        say which entry is wrong at startup rather than at the login page.
        """
        if self.auth_mode != "password":
            return self
        if not self.auth_users:
            raise ValueError(
                "AUTH_MODE=password requires AUTH_USERS: a JSON object of username to password "
                "hash. Make a hash with `python3 -m talleyrand.features.auth_password.passwords`."
            )
        for username, stored in self.auth_users.items():
            if not USERNAME_PATTERN.fullmatch(username):
                raise ValueError(
                    f"AUTH_USERS: username {username!r} must be 1-32 characters of lowercase "
                    "letters, digits, '.', '_' or '-', starting with a letter or digit."
                )
            try:
                passwords.check_hash_format(stored)
            except passwords.InvalidHashError as exc:
                raise ValueError(
                    f"AUTH_USERS: the value for {username!r} is not a password hash ({exc}). "
                    "Make one with `python3 -m talleyrand.features.auth_password.passwords`."
                ) from exc
        return self

    @model_validator(mode="after")
    def _require_google_settings_in_google_mode(self) -> "Settings":
        """
        Google mode cannot work without its credentials, and a missing one
        should fail at startup by name rather than as a broken sign-in button.
        """
        if self.auth_mode != "google":
            return self
        required = {
            "GOOGLE_CLIENT_ID": self.google_client_id,
            "GOOGLE_CLIENT_SECRET": self.google_client_secret,
            "GOOGLE_REDIRECT_URI": self.google_redirect_uri,
        }
        missing = [name for name, value in required.items() if not value]
        if missing:
            raise ValueError(
                f"AUTH_MODE=google requires {', '.join(missing)} to be set. "
                "Set AUTH_MODE=local to run a single-account instance without Google sign-in, "
                "or AUTH_MODE=password for username and password accounts."
            )
        return self


settings = Settings()
