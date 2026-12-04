from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite:///./dev.db"
    rate_limit: str = "60/minute"
    transition_delay: float = 5.0  # seconds a VM stays in provisioning/booting/stopping

    model_config = SettingsConfigDict(env_file=".env")


settings = Settings()