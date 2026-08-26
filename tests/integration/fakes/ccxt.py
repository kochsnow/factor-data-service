"""Deterministic CCXT-compatible fixture used only by Docker integration tests."""

from datetime import datetime, timezone


class binance:
    rateLimit = 0

    def __init__(self, _config=None):
        pass

    def load_markets(self):
        return {"BTC/USDT": {"active": True}}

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

    def fetch_ohlcv(self, symbol, timeframe, since=None, limit=1000):
        if symbol != "BTC/USDT":
            return []

        interval_ms = self.parse_timeframe(timeframe) * 1000
        end_ms = int(
            datetime.now(timezone.utc)
            .replace(minute=0, second=0, microsecond=0)
            .timestamp()
            * 1000
        )
        start_ms = since or end_ms
        first_ms = ((start_ms + interval_ms - 1) // interval_ms) * interval_ms
        timestamps = range(first_ms, end_ms + 1, interval_ms)
        return [
            [
                timestamp,
                100.0 + index,
                102.0 + index,
                99.0 + index,
                101.0 + index,
                10.0 + index,
            ]
            for index, timestamp in enumerate(timestamps)
        ][:limit]
