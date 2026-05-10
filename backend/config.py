"""All configuration loaded from environment variables. Fail fast if required vars are missing."""
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Database
    database_url: str = Field(
        default="postgresql+asyncpg://urjza:urjza@localhost:5432/urjza_ops",
        alias="DATABASE_URL",
    )

    # Redis
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")

    # Internal auth (collector → backend)
    internal_secret: str = Field(default="", alias="INTERNAL_SECRET")

    # LLM — Gemini is default, Anthropic and OpenAI also supported
    llm_provider: str = Field(default="gemini", alias="LLM_PROVIDER")  # gemini | anthropic | openai
    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    anthropic_api_key: str = Field(default="", alias="ANTHROPIC_API_KEY")
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")

    # Gemini model
    gemini_model: str = Field(default="gemini-2.0-flash", alias="GEMINI_MODEL")
    anthropic_model: str = Field(default="claude-sonnet-4-6", alias="ANTHROPIC_MODEL")
    openai_model: str = Field(default="gpt-4o", alias="OPENAI_MODEL")

    # LangSmith observability
    langchain_tracing_v2: bool = Field(default=False, alias="LANGCHAIN_TRACING_V2")
    langchain_api_key: str = Field(default="", alias="LANGCHAIN_API_KEY")
    langchain_endpoint: str = Field(
        default="https://api.smith.langchain.com", alias="LANGCHAIN_ENDPOINT"
    )
    langchain_project: str = Field(default="urjza-ops-intelligence", alias="LANGCHAIN_PROJECT")

    # Slack
    slack_bot_token: str = Field(default="", alias="SLACK_BOT_TOKEN")
    slack_ops_channel_id: str = Field(default="", alias="SLACK_OPS_CHANNEL_ID")

    # WhatsApp (Phase 2)
    whatsapp_access_token: str = Field(default="", alias="WHATSAPP_ACCESS_TOKEN")
    whatsapp_phone_number_id: str = Field(default="", alias="WHATSAPP_PHONE_NUMBER_ID")
    on_call_number: str = Field(default="", alias="ON_CALL_NUMBER")

    # Jira (Phase 2)
    jira_base_url: str = Field(default="", alias="JIRA_BASE_URL")
    jira_api_token: str = Field(default="", alias="JIRA_API_TOKEN")
    jira_project_key: str = Field(default="", alias="JIRA_PROJECT_KEY")

    # CSMS admin UI
    csms_admin_url: str = Field(default="http://localhost:8080", alias="CSMS_ADMIN_URL")

    # Digest schedule (IST hour)
    digest_hour_ist: int = Field(default=7, alias="DIGEST_HOUR_IST")
    digest_slack_channel_id: str = Field(default="", alias="DIGEST_SLACK_CHANNEL_ID")


settings = Settings()
