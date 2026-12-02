"""Конфигурация приложения. Все настройки читаются из переменных окружения / .env."""
from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Приложение
    app_name: str = "ai-trading-bot"
    log_level: str = "INFO"
    database_url: str = "sqlite:///./trading.db"

    # OKX
    okx_api_key: str = ""
    okx_secret: str = ""
    okx_password: str = ""
    okx_sandbox: bool = True

    # Торговая пара
    trading_symbol: str = "BTC/USDT"
    quote_currency: str = "USDT"
    timeframe: str = "15m"
    ohlcv_limit: int = 50
    orderbook_depth: int = 10

    # LLM
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    llm_temperature: float = 0.2
    llm_timeout_seconds: float = 60.0

    # Риск-менеджмент
    max_order_notional: float = 100.0
    max_position_notional: float = 1000.0
    max_balance_fraction: float = 0.5
    min_order_notional: float = 1.0
    require_available_balance: bool = True
    agent_cooldown_seconds: float = 30.0
    agent_loop_interval_seconds: float = 10.0
    allowed_order_types: str = "market,limit"
    max_limit_price_deviation: float = 0.05

    @property
    def base_currency(self) -> str:
        return self.trading_symbol.split("/")[0]

    @property
    def allowed_order_types_set(self) -> set[str]:
        return {t.strip().lower() for t in self.allowed_order_types.split(",") if t.strip()}

    @property
    def has_okx_credentials(self) -> bool:
        return bool(self.okx_api_key and self.okx_secret and self.okx_password)

    @property
    def has_llm_credentials(self) -> bool:
        return bool(self.llm_api_key)


settings = Settings()
