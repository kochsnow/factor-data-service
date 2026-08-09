# Changelog

All notable changes to this project will be documented here.

## 0.1.0 - 2026-08-09

### Added

- FastAPI health and four collection endpoints.
- Binance-first CCXT collectors for OHLCV, ticker, order book, and derivatives data.
- ClickHouse schema aligned with the Collector insert contracts.
- Local Docker Compose deployment bound to loopback interfaces.
- Offline API contract tests and an opt-in API-to-database smoke script.
- Explicit scope, verification provenance, security policy, and release manifest.
- Static release acceptance: 9 offline tests, Compose parsing, source parity, and secret-pattern scanning passed.
