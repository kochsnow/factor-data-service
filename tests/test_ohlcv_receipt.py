from datetime import datetime, timedelta, timezone

from ingestion.cex.ohlcv_collector import OHLCVCollector

UTC = timezone.utc


class FakeExchange:
    rateLimit = 0

    @staticmethod
    def parse_timeframe(timeframe):
        return {
            "1m": 60,
            "5m": 300,
            "15m": 900,
            "1h": 3600,
            "4h": 14400,
            "1d": 86400,
        }[timeframe]


class FakeQueryResult:
    def __init__(self, timestamps_ms):
        self.result_rows = [(timestamp // 1000,) for timestamp in timestamps_ms]


class FakeClickHouse:
    def __init__(self, existing=()):
        self.existing = set(existing)
        self.queries = []
        self.inserts = []

    def query(self, query, parameters):
        self.queries.append((query, parameters))
        return FakeQueryResult(self.existing)

    def insert(self, table, rows, column_names):
        self.inserts.append((table, rows, column_names))


def make_collector(existing=()):
    collector = OHLCVCollector.__new__(OHLCVCollector)
    collector.exchange_name = "binance"
    collector.config = {}
    collector.exchange = FakeExchange()
    collector.ch_client = FakeClickHouse(existing)
    collector.freshness_max_intervals = 2
    return collector


def candle(timestamp_ms, close=100.0):
    return [timestamp_ms, 99.0, 102.0, 98.0, close, 10.0]


def current_hour_ms():
    now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    return int(now.timestamp() * 1000)


def test_historical_pagination_uses_requested_timeframe(monkeypatch):
    collector = make_collector()
    calls = []
    interval_ms = 4 * 3_600_000

    def fetch(_symbol, _timeframe, limit, since):
        calls.append(since)
        if len(calls) == 1:
            return [candle(since + index * interval_ms) for index in range(limit)]
        return []

    monkeypatch.setattr(collector, "fetch_ohlcv", fetch)

    result = collector.fetch_historical_ohlcv(
        "BTC/USDT", "4h", days_back=365
    )

    assert len(result) == 1000
    assert len(calls) == 2
    assert calls[1] == calls[0] + 1000 * interval_ms


def test_receipt_counts_new_and_duplicate_keys(monkeypatch):
    latest = current_hour_ms()
    previous = latest - 3_600_000
    collector = make_collector(existing={previous})
    monkeypatch.setattr(
        collector,
        "fetch_historical_ohlcv",
        lambda *args: [candle(previous), candle(latest), candle(latest)],
    )

    receipt = collector.collect_and_store_ohlcv_with_receipt(
        "BTC/USDT", "1h", days_back=1
    )

    assert receipt.ok is True
    assert receipt.accepted is True
    assert receipt.rows_fetched == 3
    assert receipt.rows_written == 1
    assert receipt.duplicate_keys == 2
    assert receipt.fresh is True
    assert receipt.first_event_time < receipt.last_event_time
    assert receipt.freshness_threshold_seconds == 7200
    assert len(collector.ch_client.inserts) == 1
    assert len(collector.ch_client.inserts[0][1]) == 1


def test_repeat_collection_is_an_accepted_idempotent_noop(monkeypatch):
    latest = current_hour_ms()
    previous = latest - 3_600_000
    collector = make_collector(existing={previous, latest})
    monkeypatch.setattr(
        collector,
        "fetch_historical_ohlcv",
        lambda *args: [candle(previous), candle(latest)],
    )

    receipt = collector.collect_and_store_ohlcv_with_receipt(
        "BTC/USDT", "1h", days_back=1
    )

    assert receipt.ok is True
    assert receipt.accepted is True
    assert receipt.rows_fetched == 2
    assert receipt.rows_written == 0
    assert receipt.duplicate_keys == 2
    assert collector.ch_client.inserts == []


def test_stale_collection_is_reported_but_not_accepted(monkeypatch):
    stale = int((datetime.now(UTC) - timedelta(hours=3)).timestamp() * 1000)
    collector = make_collector()
    monkeypatch.setattr(
        collector, "fetch_historical_ohlcv", lambda *args: [candle(stale)]
    )

    receipt = collector.collect_and_store_ohlcv_with_receipt(
        "BTC/USDT", "1h", days_back=1
    )

    assert receipt.ok is True
    assert receipt.fresh is False
    assert receipt.accepted is False
    assert receipt.freshness_lag_seconds > receipt.freshness_threshold_seconds


def test_empty_collection_returns_rejected_receipt(monkeypatch):
    collector = make_collector()
    monkeypatch.setattr(collector, "fetch_historical_ohlcv", lambda *args: [])

    receipt = collector.collect_and_store_ohlcv_with_receipt(
        "BTC/USDT", "1h", days_back=1
    )

    assert receipt.ok is False
    assert receipt.accepted is False
    assert receipt.rows_fetched == 0
    assert receipt.rows_written == 0
    assert receipt.first_event_time is None
    assert receipt.last_event_time is None


def test_v1_boolean_contract_maps_receipt_errors_to_false(monkeypatch):
    collector = make_collector()

    def fail(*args):
        raise RuntimeError("upstream secret-bearing error")

    monkeypatch.setattr(collector, "collect_and_store_ohlcv_with_receipt", fail)

    assert collector.collect_and_store_ohlcv("BTC/USDT", "1h", days_back=1) is False
