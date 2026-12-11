from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    openai_api_key: str = ""
    model_build: str = "gpt-6.2-sol"  # placeholder: use the id your account lists
    model_route: str = "gpt-6-luna"  # placeholder
    database_url: str = "sqlite+aiosqlite:///./dev.db"
    cap_usd_per_run: float = 2.00
    cap_usd_per_workspace_day: float = 5.00
    max_turns: int = 60


settings = Settings()
