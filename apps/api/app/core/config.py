from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "local"
    trading_mode: str = "paper"
    database_url: str = "postgresql+psycopg://quant:quant@localhost:5432/quant"
    redis_url: str = "redis://localhost:6379/0"
    live_trading_enabled: bool = False
    manual_stop: bool = False
    max_order_quantity: int = 10000
    qmt_enabled: bool = False
    qmt_account_id: str = ""
    qmt_client_path: str = ""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
