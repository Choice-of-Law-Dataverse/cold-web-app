from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    """Application settings using Pydantic Settings for automatic environment variable loading."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    SQL_CONN_STRING: str | None = None
    """Main database, for API queries. Its role only needs to read."""
    MODERATION_SQL_CONN_STRING: str | None = None
    """Main database, for adding approved suggestions. Falls back to `SQL_CONN_STRING`."""
    OPENAI_API_KEY: str | None = None
    OPENROUTER_API_KEY: str | None = None
    """TypeSafe Jev via OpenRouter; the case analyzer's classification steps use it when set."""
    JEV_BASE_URL: str = "https://openrouter.ai/api"
    JEV_MODEL: str = "typesafe/jev-1.16"
    TEST: str | None = None
    # Logging configuration
    LOG_LEVEL: str = "INFO"
    LOGFIRE_TOKEN: str | None = None
    # NocoDB configuration
    NOCODB_BASE_URL: str | None = None
    NOCODB_API_TOKEN: str | None = None
    NOCODB_POSTGRES_SCHEMA: str | None = None
    # Suggestions storage configuration
    SUGGESTIONS_SQL_CONN_STRING: str | None = None
    # Auth0 configuration
    AUTH0_DOMAIN: str | None = None
    AUTH0_AUDIENCE: str | None = None
    # Frontend API key for request validation
    API_KEY: str | None = None
    # Azure Storage configuration
    AZURE_STORAGE_ACCOUNT: str = "choiceoflaw"
    AZURE_STORAGE_CONTAINER: str = "cold-case-analysis"
    # Email notification configuration (Resend)
    RESEND_API_KEY: str | None = None
    NOTIFICATION_SENDER_EMAIL: str = "CoLD <notifications@mail.cold.global>"
    ADMIN_NOTIFICATION_EMAILS: str | None = None


config = Config()
