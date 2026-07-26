from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Caspian
    caspian_api_key: str = ""
    caspian_base_url: str = "https://api.trycaspianai.com"
    slack_client_id: str = ""
    slack_client_secret: str = ""
    slack_signing_secret: str = ""
    telegram_bot_token: str = ""

    # GitHub
    github_webhook_secret: str = "meridian_secret"
    github_token: str = ""
    target_github_repo: str = "praju120056/meridian-demo"

    # Gemini LLM
    gemini_api_key: str = ""
    llm_model: str = "gemini-2.5-flash"

    # Meridian
    meridian_sensitive_paths_raw: str = (
        "src/auth/**,src/security/**,.github/workflows/**,infra/**,migrations/**"
    )
    database_url: str = "sqlite:///meridian.db"
    port: int = 8000

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def sensitive_paths(self) -> List[str]:
        return [p.strip() for p in self.meridian_sensitive_paths_raw.split(",") if p.strip()]


settings = Settings()
