from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.main import app, health
from app.routers import derivatives, ohlcv, ohlcv_v2, orderbook, ticker
from ingestion.cex.ohlcv_collector import OHLCVCollectionReceipt

UTC = timezone.utc


class FakeCollector:
    def __init__(self) -> None:
        self.calls = []

    def collect_and_store_ohlcv(self, symbol, timeframe, days_back):
        self.calls.append(("ohlcv", symbol, timeframe, days_back))
        return True

    def collect_and_store_ohlcv_with_receipt(self, symbol, timeframe, days_back):
        self.calls.append(("ohlcv-v2", symbol, timeframe, days_back))
        return OHLCVCollectionReceipt(
            collection_id="018f4a10-f3df-7d4d-9126-a7f40e255000",
            ok=True,
            accepted=True,
            symbol=symbol,
            timeframe=timeframe,
            exchange="binance",
            requested_days_back=days_back,
            rows_fetched=24,
            rows_written=24,
            duplicate_keys=0,
            first_event_time=datetime(2026, 8, 24, tzinfo=UTC),
            last_event_time=datetime(2026, 8, 25, tzinfo=UTC),
            fresh=True,
            freshness_lag_seconds=1800,
            freshness_threshold_seconds=7200,
            duration_ms=123,
        )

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


def test_openapi_contains_public_routes():
    paths = app.openapi()["paths"]
    assert set(paths) == {
        "/health",
        "/api/v1/data/collect/ohlcv",
        "/api/v1/data/collect/ticker",
        "/api/v1/data/collect/orderbook",
        "/api/v1/data/collect/derivatives",
        "/api/v2/data/collect/ohlcv",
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


def test_ohlcv_v2_route_returns_acceptance_receipt(monkeypatch):
    collector = FakeCollector()
    monkeypatch.setattr(ohlcv_v2, "build_ohlcv_collector", lambda exchange: collector)

    response = ohlcv_v2.collect_ohlcv_v2(
        ohlcv_v2.CollectOHLCVV2Request(
            symbol=" btc/usdt ", timeframe="1H", days_back=1, exchange="BINANCE"
        )
    )

    assert response.ok is True
    assert response.accepted is True
    assert response.rows_fetched == 24
    assert response.rows_written == 24
    assert response.fresh is True
    assert collector.calls == [("ohlcv-v2", "BTC/USDT", "1h", 1)]


def test_ohlcv_v2_masks_upstream_error_details(monkeypatch):
    def fail(_exchange):
        raise RuntimeError("https://user:secret@upstream.invalid")

    monkeypatch.setattr(ohlcv_v2, "build_ohlcv_collector", fail)

    with pytest.raises(HTTPException) as exc_info:
        ohlcv_v2.collect_ohlcv_v2(
            ohlcv_v2.CollectOHLCVV2Request(symbol="BTC/USDT")
        )

    assert exc_info.value.status_code == 502
    assert exc_info.value.detail == "OHLCV collection failed"
    assert "secret" not in str(exc_info.value.detail)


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
        assert table_name in source
        assert f"CREATE TABLE IF NOT EXISTS default.{table_name}" in schema
