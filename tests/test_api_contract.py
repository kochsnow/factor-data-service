from pathlib import Path

import pytest
from pydantic import ValidationError

from app.main import app, health
from app import config
from app.routers import derivatives, ohlcv, orderbook, ticker


class FakeCollector:
    def __init__(self) -> None:
        self.calls = []

    def collect_and_store_ohlcv(self, symbol, timeframe, days_back):
        self.calls.append(("ohlcv", symbol, timeframe, days_back))
        return True

    def collect_and_store_ticker(self, symbol):
        self.calls.append(("ticker", symbol))
        return True

    def collect_and_store_orderbook(self, symbol, limit):
        self.calls.append(("orderbook", symbol, limit))
        return True

    def collect_and_store_derivatives(self, symbol):
        self.calls.append(("derivatives", symbol))
        return True


def test_health_contract():
    assert health() == {"status": "ok", "service": "data-service"}


def test_ccxt_proxy_uses_https_proxy_setting(monkeypatch):
    monkeypatch.setenv("CEX_HTTPS_PROXY", "http://host.docker.internal:7890")

    ccxt_config = config.get_ccxt_config("binance")

    assert ccxt_config["httpsProxy"] == "http://host.docker.internal:7890"
    assert "proxy" not in ccxt_config


def test_openapi_contains_public_routes():
    paths = app.openapi()["paths"]
    assert set(paths) == {
        "/health",
        "/api/v1/data/collect/ohlcv",
        "/api/v1/data/collect/ticker",
        "/api/v1/data/collect/orderbook",
        "/api/v1/data/collect/derivatives",
    }


def test_ohlcv_route_delegates_to_collector(monkeypatch):
    collector = FakeCollector()
    monkeypatch.setattr(ohlcv, "build_ohlcv_collector", lambda exchange: collector)

    response = ohlcv.collect_ohlcv(
        ohlcv.CollectOHLCVRequest(
            symbol="BTC/USDT", timeframe="1h", days_back=1, exchange="binance"
        )
    )

    assert response.ok is True
    assert collector.calls == [("ohlcv", "BTC/USDT", "1h", 1)]


def test_ticker_route_delegates_to_collector(monkeypatch):
    collector = FakeCollector()
    monkeypatch.setattr(ticker, "build_ticker_collector", lambda exchange: collector)

    response = ticker.collect_ticker(
        ticker.CollectTickerRequest(symbol="ETH/USDT", exchange="binance")
    )

    assert response.ok is True
    assert collector.calls == [("ticker", "ETH/USDT")]


def test_orderbook_route_delegates_to_collector(monkeypatch):
    collector = FakeCollector()
    monkeypatch.setattr(orderbook, "build_orderbook_collector", lambda exchange: collector)

    response = orderbook.collect_orderbook(
        orderbook.CollectOrderbookRequest(
            symbol="SOL/USDT", limit=20, exchange="binance"
        )
    )

    assert response.ok is True
    assert collector.calls == [("orderbook", "SOL/USDT", 20)]


def test_derivatives_route_delegates_to_collector(monkeypatch):
    collector = FakeCollector()
    monkeypatch.setattr(
        derivatives, "build_derivatives_collector", lambda exchange: collector
    )

    response = derivatives.collect_derivatives(
        derivatives.CollectDerivativesRequest(
            symbol="BTC/USDT:USDT", exchange="binance"
        )
    )

    assert response.ok is True
    assert collector.calls == [("derivatives", "BTC/USDT:USDT")]


@pytest.mark.parametrize(
    ("model", "kwargs"),
    [
        (ohlcv.CollectOHLCVRequest, {"symbol": "BTC/USDT", "days_back": 0}),
        (orderbook.CollectOrderbookRequest, {"symbol": "BTC/USDT", "limit": 0}),
    ],
)
def test_request_bounds_are_enforced(model, kwargs):
    with pytest.raises(ValidationError):
        model(**kwargs)


def test_collector_table_names_exist_in_canonical_schema():
    project_root = Path(__file__).resolve().parents[1]
    schema = (project_root / "clickhouse/initdb/01_market_tables.sql").read_text()
    collectors = {
        "ohlcv_collector.py": "ods_market_klines",
        "ticker_collector.py": "ods_market_tickers",
        "orderbook_collector.py": "ods_market_orderbooks",
        "derivatives_collector.py": "ods_market_derivatives",
    }

    for filename, table_name in collectors.items():
        source = (project_root / "ingestion/cex" / filename).read_text()
        assert f"table_name = '{table_name}'" in source
        assert f"CREATE TABLE IF NOT EXISTS default.{table_name}" in schema
