#!/usr/bin/env python3
"""Collect OHLCV candles and persist new keys to ClickHouse."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set
from uuid import uuid4

logger = logging.getLogger(__name__)
UTC = timezone.utc

_TABLE_NAME = "ods_market_klines"
_COLUMN_NAMES = [
    "ts",
    "symbol",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "exchange",
    "timeframe",
    "ingest_ts",
]


@dataclass(frozen=True)
class OHLCVCollectionReceipt:
    """Auditable outcome returned by the v0.2 collection path."""

    collection_id: str
    ok: bool
    accepted: bool
    symbol: str
    timeframe: str
    exchange: str
    requested_days_back: int
    rows_fetched: int
    rows_written: int
    duplicate_keys: int
    first_event_time: Optional[datetime]
    last_event_time: Optional[datetime]
    fresh: bool
    freshness_lag_seconds: Optional[int]
    freshness_threshold_seconds: int
    duration_ms: int


class OHLCVCollector:
    """Collect centralized-exchange candles and store previously unseen keys."""

    def __init__(self, exchange_name: str = "binance", config: Optional[Dict] = None):
        import ccxt
        from clickhouse_connect import get_client

        self.exchange_name = exchange_name.lower()
        self.config = config or {}
        self.exchange = getattr(ccxt, self.exchange_name)(self.config)
        self.exchange.load_markets()
        self.ch_client = get_client(
            host=self.config.get("clickhouse_host", "localhost"),
            port=self.config.get("clickhouse_port", 8123),
            username=self.config.get("clickhouse_user", "default"),
            password=self.config.get("clickhouse_password", ""),
            database=self.config.get("clickhouse_database", "default"),
        )
        self.freshness_max_intervals = max(
            1, int(self.config.get("freshness_max_intervals", 2))
        )
        logger.info("Initialized OHLCV collector for %s", self.exchange_name)

    def _timeframe_seconds(self, timeframe: str) -> int:
        seconds = int(self.exchange.parse_timeframe(timeframe))
        if seconds <= 0:
            raise ValueError(f"invalid timeframe: {timeframe}")
        return seconds

    def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str = "1h",
        limit: int = 1000,
        since: Optional[int] = None,
    ) -> List[List]:
        candles = self.exchange.fetch_ohlcv(symbol, timeframe, since, limit)
        logger.debug(
            "Fetched %d OHLCV candles for %s %s", len(candles), symbol, timeframe
        )
        return candles

    def fetch_historical_ohlcv(
        self, symbol: str, timeframe: str = "1h", days_back: int = 30
    ) -> List[List]:
        """Fetch pages using the requested timeframe instead of 1h assumptions."""

        timeframe_ms = self._timeframe_seconds(timeframe) * 1000
        end_ms = int(datetime.now(UTC).timestamp() * 1000)
        since_ms = int(
            (datetime.now(UTC) - timedelta(days=days_back)).timestamp() * 1000
        )
        all_candles: List[List] = []
        limit = 1000

        while since_ms <= end_ms:
            candles = self.fetch_ohlcv(symbol, timeframe, limit, since_ms)
            if not candles:
                break

            valid_candles = [candle for candle in candles if len(candle) >= 6]
            if not valid_candles:
                break
            all_candles.extend(valid_candles)

            last_timestamp = max(int(candle[0]) for candle in valid_candles)
            next_since_ms = last_timestamp + timeframe_ms
            if next_since_ms <= since_ms or next_since_ms > end_ms:
                break
            since_ms = next_since_ms

            if len(candles) < limit:
                break
            rate_limit_ms = max(0, int(getattr(self.exchange, "rateLimit", 0)))
            if rate_limit_ms:
                time.sleep(min(rate_limit_ms / 1000, 1.0))

        logger.info(
            "Fetched total %d historical OHLCV candles for %s",
            len(all_candles),
            symbol,
        )
        return all_candles

    @staticmethod
    def _deduplicate_fetched_candles(
        candles: Iterable[Sequence[Any]],
    ) -> tuple[List[List], int]:
        unique_by_timestamp: Dict[int, List] = {}
        duplicate_keys = 0
        for candle in candles:
            timestamp_ms = int(candle[0])
            if timestamp_ms in unique_by_timestamp:
                duplicate_keys += 1
                continue
            unique_by_timestamp[timestamp_ms] = list(candle[:6])
        unique_candles = [
            unique_by_timestamp[key] for key in sorted(unique_by_timestamp)
        ]
        return unique_candles, duplicate_keys

    def _existing_timestamps(
        self,
        symbol: str,
        timeframe: str,
        first_timestamp_ms: int,
        last_timestamp_ms: int,
    ) -> Set[int]:
        result = self.ch_client.query(
            f"""
            SELECT toUnixTimestamp(ts)
            FROM {_TABLE_NAME}
            WHERE symbol = {{symbol:String}}
              AND timeframe = {{timeframe:String}}
              AND exchange = {{exchange:String}}
              AND ts >= fromUnixTimestamp({{first_second:UInt64}})
              AND ts <= fromUnixTimestamp({{last_second:UInt64}})
            """,
            parameters={
                "symbol": symbol.replace("/", ""),
                "timeframe": timeframe,
                "exchange": self.exchange_name,
                "first_second": first_timestamp_ms // 1000,
                "last_second": last_timestamp_ms // 1000,
            },
        )
        return {int(row[0]) * 1000 for row in result.result_rows}

    def store_ohlcv_to_clickhouse(
        self, symbol: str, timeframe: str, ohlcv_data: Sequence[Sequence[Any]]
    ) -> int:
        """Insert candles and return the number of rows acknowledged for insert."""

        ingest_time = datetime.now(UTC).replace(tzinfo=None)
        rows = []
        for candle in ohlcv_data:
            timestamp, open_price, high_price, low_price, close_price, volume = candle[:6]
            rows.append(
                [
                    datetime.fromtimestamp(int(timestamp) / 1000, tz=UTC).replace(
                        tzinfo=None
                    ),
                    symbol.replace("/", ""),
                    float(open_price),
                    float(high_price),
                    float(low_price),
                    float(close_price),
                    float(volume),
                    self.exchange_name,
                    timeframe,
                    ingest_time,
                ]
            )

        if rows:
            self.ch_client.insert(_TABLE_NAME, rows, column_names=_COLUMN_NAMES)
        logger.info(
            "Stored %d new OHLCV records for %s %s", len(rows), symbol, timeframe
        )
        return len(rows)

    def collect_and_store_ohlcv_with_receipt(
        self, symbol: str, timeframe: str = "1h", days_back: int = 7
    ) -> OHLCVCollectionReceipt:
        """Collect, idempotently insert, and return a v0.2 acceptance receipt."""

        started_ns = time.monotonic_ns()
        collection_id = str(uuid4())
        timeframe_seconds = self._timeframe_seconds(timeframe)
        freshness_threshold_seconds = (
            timeframe_seconds * self.freshness_max_intervals
        )
        fetched = self.fetch_historical_ohlcv(symbol, timeframe, days_back)
        unique_candles, duplicate_keys = self._deduplicate_fetched_candles(fetched)

        if not unique_candles:
            return OHLCVCollectionReceipt(
                collection_id=collection_id,
                ok=False,
                accepted=False,
                symbol=symbol,
                timeframe=timeframe,
                exchange=self.exchange_name,
                requested_days_back=days_back,
                rows_fetched=0,
                rows_written=0,
                duplicate_keys=duplicate_keys,
                first_event_time=None,
                last_event_time=None,
                fresh=False,
                freshness_lag_seconds=None,
                freshness_threshold_seconds=freshness_threshold_seconds,
                duration_ms=(time.monotonic_ns() - started_ns) // 1_000_000,
            )

        first_timestamp_ms = int(unique_candles[0][0])
        last_timestamp_ms = int(unique_candles[-1][0])
        existing_timestamps = self._existing_timestamps(
            symbol,
            timeframe,
            first_timestamp_ms,
            last_timestamp_ms,
        )
        new_candles = [
            candle
            for candle in unique_candles
            if int(candle[0]) not in existing_timestamps
        ]
        duplicate_keys += len(unique_candles) - len(new_candles)
        rows_written = self.store_ohlcv_to_clickhouse(
            symbol, timeframe, new_candles
        )

        first_event_time = datetime.fromtimestamp(
            first_timestamp_ms / 1000, tz=UTC
        )
        last_event_time = datetime.fromtimestamp(last_timestamp_ms / 1000, tz=UTC)
        freshness_lag_seconds = max(
            0, int((datetime.now(UTC) - last_event_time).total_seconds())
        )
        fresh = freshness_lag_seconds <= freshness_threshold_seconds

        return OHLCVCollectionReceipt(
            collection_id=collection_id,
            ok=True,
            accepted=fresh,
            symbol=symbol,
            timeframe=timeframe,
            exchange=self.exchange_name,
            requested_days_back=days_back,
            rows_fetched=len(fetched),
            rows_written=rows_written,
            duplicate_keys=duplicate_keys,
            first_event_time=first_event_time,
            last_event_time=last_event_time,
            fresh=fresh,
            freshness_lag_seconds=freshness_lag_seconds,
            freshness_threshold_seconds=freshness_threshold_seconds,
            duration_ms=(time.monotonic_ns() - started_ns) // 1_000_000,
        )

    def collect_and_store_ohlcv(
        self, symbol: str, timeframe: str = "1h", days_back: int = 7
    ) -> bool:
        """Keep the v0.1 boolean contract while using the v0.2 implementation."""

        try:
            return self.collect_and_store_ohlcv_with_receipt(
                symbol, timeframe, days_back
            ).ok
        except Exception as exc:
            logger.error(
                "Failed to collect and store OHLCV for %s (%s)",
                symbol,
                type(exc).__name__,
            )
            return False
