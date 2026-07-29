from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "local"
    trading_mode: str = "paper"
    database_url: str = "postgresql+psycopg://quant:quant@localhost:5432/quant"
    redis_url: str = "redis://localhost:6379/0"
    live_trading_enabled: bool = False
    manual_stop: bool = False
    max_order_quantity: int = 10000
    max_single_position_ratio: float = 0.2
    max_total_position_ratio: float = 0.8
    daily_loss_limit: float = 0.03
    qmt_enabled: bool = False
    qmt_account_id: str = ""
    qmt_client_path: str = ""
    market_data_provider: str = "csv"
    market_data_path: str = "data/sample"
    market_data_cache_path: str = "data/cache/market"
    guolian_block_path: str = "~/Documents/GLZQ/BlockUpdate"
    guolian_watchlist_path: str = "~/Documents/GLZQ/cloud_store"
    akshare_enabled: bool = False
    akshare_adjust: str = ""
    eastmoney_enabled: bool = False
    eastmoney_adjust: str = ""
    hybrid_market_enabled: bool = False
    market_data_live_quote_enabled: bool = False
    market_data_live_quote_timeout: float = 2.0
    sector_quote_focus_seconds: float = 3.0
    sector_quote_background_seconds: float = 10.0
    sector_quote_focus_ttl_seconds: float = 30.0
    sector_quote_batch_size: int = 80
    sector_quote_max_backoff_seconds: float = 30.0
    sector_tracker_auto_refresh_enabled: bool = True
    sector_tracker_auto_refresh_seconds: float = 900.0
    tushare_enabled: bool = False
    tushare_token: str = ""
    research_enabled: bool = True
    research_fetch_enabled: bool = True
    research_fetch_timeout: float = 3.0
    research_events_path: str = "data/research/events.json"
    report_bot_webhook_url: str = ""
    report_bot_provider: str = "generic"
    report_bot_timeout: float = 3.0
    paper_min_return_rate: float = 0.0
    paper_max_rejected_orders: int = 0
    paper_initial_cash: float = 10_000_000.0
    paper_auto_trading_enabled: bool = False
    paper_auto_poll_seconds: float = 5.0
    paper_auto_order_amount: float = 100_000.0
    paper_auto_max_positions: int = 100
    paper_auto_max_positions_per_board: int = 6
    paper_auto_max_order_quantity: int = 1_000_000
    paper_auto_signal_max_age_minutes: int = 10
    paper_mobile_notify_enabled: bool = False
    serverchan_sendkey: str = ""
    trade_voice_enabled: bool = True
    trade_voice_tts_command: str = ""
    trade_voice_model: str = "mlx-community/Kokoro-82M-8bit"
    trade_voice_voice: str = "zf_xiaoxiao"
    trade_voice_speed: float = 0.92
    trade_voice_timeout_seconds: float = 45.0

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
