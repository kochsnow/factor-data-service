# Student v0.1 Reproduction Report

## Scope

This report records a fresh-clone reproduction of the FastAPI, Binance, and ClickHouse path at commit `284e5a1e99b62463c15efe9af958e4f227b66499` from `https://github.com/ZOT-217/factor-data-service.git`.

## Results

- Offline contract tests: `10 passed` (`pytest -q`). The current commit includes the proxy regression test, so the count is 10 rather than the older 9-test baseline.
- Docker Compose: ClickHouse and `data-service` both healthy.
- Health response: `{"status":"ok","service":"data-service"}`.
- OHLCV response: `ok: true` for `BTC/USDT`, `1h`, `days_back: 1`, exchange `binance`.
- ClickHouse query: `BTCUSDT`, `1h`, `48` rows, timestamps `2026-08-20 11:00:00` through `2026-08-21 12:00:00`. The count reflects repeated verification runs; it confirms real records exist in `ods_market_klines`.

## Evidence

- [Environment](environment.md)
- [Commands](commands.md)
- [Health response](evidence/health-response.json)
- [OHLCV response](evidence/ohlcv-response.json)
- [ClickHouse count](evidence/clickhouse-count.txt)
- [Issues and resolutions](issues.md)
