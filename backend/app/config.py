from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite+aiosqlite:///./agentkit.db"
    llm_backend: str = "mock"
    allow_local_llm: bool = False
    local_llm_base_url: str = "http://localhost:8080/v1"
    local_llm_model: str = "qwen3.5-9b-q6_k"
    local_llm_timeout: float = 30.0
    run_timeout_seconds: int = 60
    debug: bool = False


settings = Settings()
