"""
Configuration settings for the Talleyrand backend.
Should be split in the future, so that each app registers its own settings.
"""

from typing import Literal

from pydantic import AnyUrl, EmailStr, Field, HttpUrl, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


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
    auth_mode: Literal["google", "local"] = Field(
        default="google",
        description="Authentication mode: 'google' (OAuth) or 'local' (single account, no sign-in)",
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

    log_llm_requests: bool = Field(
        default=False,
        description="Log full LLM responses to console",
    )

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
                "Set AUTH_MODE=local to run a single-account instance without Google sign-in."
            )
        return self


settings = Settings()
