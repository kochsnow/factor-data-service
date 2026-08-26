# Changelog

All notable changes to this project will be documented here.

## 0.2.0 - 2026-08-26

### Added

- `POST /api/v2/data/collect/ohlcv` with collection, write, duplicate, timing, and
  freshness evidence.
- Stable `collection_id` correlation and explicit `ok` versus `accepted` states.
- Application-level repeat protection against existing OHLCV business keys.
- Deterministic API-to-ClickHouse integration test for first and repeat calls.

### Changed

- OHLCV pagination now derives its step from the requested timeframe.
- OHLCV event times are normalized through UTC.
- The v0.1 boolean endpoint remains backward compatible and delegates to the v0.2
  collector implementation.
- Python 3.10 and 3.11 are both supported by the package contract.

## 0.1.0 - 2026-08-09

### Added

- FastAPI health and four collection endpoints.
- Binance-first CCXT collectors for OHLCV, ticker, order book, and derivatives data.
- ClickHouse schema aligned with the Collector insert contracts.
- Local Docker Compose deployment bound to loopback interfaces.
- Offline API contract tests and an opt-in API-to-database smoke script.
- Explicit scope, verification provenance, security policy, and release manifest.
- Static release acceptance: 9 offline tests, Compose parsing, source parity, and secret-pattern scanning passed.
