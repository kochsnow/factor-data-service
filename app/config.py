import os
from typing import Any, Dict, Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=True,
        extra="ignore",
    )

    APP_NAME: str = "data-service"
    API_PREFIX: str = os.getenv("DATA_SERVICE_API_PREFIX", "/api/v1")

    DEFAULT_EXCHANGE: str = os.getenv("DATA_SERVICE_DEFAULT_EXCHANGE", "binance")
    DEFAULT_TIMEFRAME: str = os.getenv("DATA_SERVICE_DEFAULT_TIMEFRAME", "1h")
    DEFAULT_DAYS_BACK: int = int(os.getenv("DATA_SERVICE_DEFAULT_DAYS_BACK", "7"))

    LOG_LEVEL: str = os.getenv("DATA_SERVICE_LOG_LEVEL", "INFO")

    CLICKHOUSE_HOST: str = os.getenv("CLICKHOUSE_HOST", "clickhouse")
    CLICKHOUSE_PORT: int = int(os.getenv("CLICKHOUSE_PORT", "8123"))
    CLICKHOUSE_USER: str = os.getenv("CLICKHOUSE_USER", "default")
    CLICKHOUSE_PASSWORD: str = os.getenv("CLICKHOUSE_PASSWORD", "")
    CLICKHOUSE_DATABASE: str = os.getenv("CLICKHOUSE_DATABASE", "default")

    CEX_ENABLE_RATE_LIMIT: bool = os.getenv("CEX_ENABLE_RATE_LIMIT", "true").lower() in {
        "1",
        "true",
        "yes",
    }
    CEX_TIMEOUT_MS: int = int(os.getenv("CEX_TIMEOUT_MS", "30000"))

settings = Settings()


def get_clickhouse_config() -> Dict[str, Any]:
    return {
        "clickhouse_host": settings.CLICKHOUSE_HOST,
        "clickhouse_port": settings.CLICKHOUSE_PORT,
        "clickhouse_user": settings.CLICKHOUSE_USER,
        "clickhouse_password": settings.CLICKHOUSE_PASSWORD,
        "clickhouse_database": settings.CLICKHOUSE_DATABASE,
    }


def _get_exchange_env_prefix(exchange_name: str) -> str:
    return exchange_name.strip().upper()


def get_ccxt_config(exchange_name: str) -> Dict[str, Any]:
    prefix = _get_exchange_env_prefix(exchange_name)
    api_key = os.getenv(f"{prefix}_API_KEY", "")
    api_secret = os.getenv(f"{prefix}_API_SECRET", "")
    passphrase = os.getenv(f"{prefix}_PASSPHRASE", "")
    proxy = os.getenv("CEX_HTTPS_PROXY", "").strip()

    cfg: Dict[str, Any] = {
        "enableRateLimit": settings.CEX_ENABLE_RATE_LIMIT,
        "timeout": settings.CEX_TIMEOUT_MS,
    }

    if proxy:
        # CCXT disables requests' proxy environment lookup; configure its
        # explicit HTTPS proxy option for exchange API calls.
        cfg["httpsProxy"] = proxy
    if api_key:
        cfg["apiKey"] = api_key
    if api_secret:
        cfg["secret"] = api_secret
    if passphrase:
        cfg["password"] = passphrase

    return cfg


def build_ohlcv_collector(exchange_name: Optional[str] = None):
    import sys

    ingestion_path = os.getenv("INGESTION_PATH", "/app/ingestion")
    if ingestion_path not in sys.path:
        sys.path.insert(0, ingestion_path)

    from cex.ohlcv_collector import OHLCVCollector

    exchange = (exchange_name or settings.DEFAULT_EXCHANGE).lower()
    config: Dict[str, Any] = {}
    config.update(get_ccxt_config(exchange))
    config.update(get_clickhouse_config())

    return OHLCVCollector(exchange, config=config)


def build_ticker_collector(exchange_name: Optional[str] = None):
    import sys

    ingestion_path = os.getenv("INGESTION_PATH", "/app/ingestion")
    if ingestion_path not in sys.path:
        sys.path.insert(0, ingestion_path)

    from cex.ticker_collector import TickerCollector

    exchange = (exchange_name or settings.DEFAULT_EXCHANGE).lower()
    config: Dict[str, Any] = {}
    config.update(get_ccxt_config(exchange))
    config.update(get_clickhouse_config())

    return TickerCollector(exchange, config=config)


def build_orderbook_collector(exchange_name: Optional[str] = None):
    import sys

    ingestion_path = os.getenv("INGESTION_PATH", "/app/ingestion")
    if ingestion_path not in sys.path:
        sys.path.insert(0, ingestion_path)

    from cex.orderbook_collector import OrderBookCollector

    exchange = (exchange_name or settings.DEFAULT_EXCHANGE).lower()
    config: Dict[str, Any] = {}
    config.update(get_ccxt_config(exchange))
    config.update(get_clickhouse_config())

    return OrderBookCollector(exchange, config=config)


def build_derivatives_collector(exchange_name: Optional[str] = None):
    import sys

    ingestion_path = os.getenv("INGESTION_PATH", "/app/ingestion")
    if ingestion_path not in sys.path:
        sys.path.insert(0, ingestion_path)

    from cex.derivatives_collector import DerivativesCollector

    exchange = (exchange_name or settings.DEFAULT_EXCHANGE).lower()
    config: Dict[str, Any] = {}
    config.update(get_ccxt_config(exchange))
    config.update(get_clickhouse_config())

    return DerivativesCollector(exchange, config=config)
