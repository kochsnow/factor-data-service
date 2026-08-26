# Factor Data Service

Factor Data Service is a small, inspectable vertical slice for collecting centralized-exchange market data through a FastAPI API and storing it in ClickHouse.

Version `0.2.0` adds an auditable OHLCV collection receipt, freshness acceptance,
and idempotent repeat handling while preserving every v0.1 endpoint:

```text
HTTP -> FastAPI -> CCXT -> clickhouse-connect -> ClickHouse ODS tables
```

It deliberately does not include factor computation, strategy generation, backtesting, trading, Airflow, or an agent runtime.

## What is included

| Endpoint | Data | Destination |
| --- | --- | --- |
| `GET /health` | Service health | — |
| `POST /api/v1/data/collect/ohlcv` | Candles | `ods_market_klines` |
| `POST /api/v2/data/collect/ohlcv` | Candles plus collection receipt | `ods_market_klines` |
| `POST /api/v1/data/collect/ticker` | Latest ticker | `ods_market_tickers` |
| `POST /api/v1/data/collect/orderbook` | Bid/ask levels | `ods_market_orderbooks` |
| `POST /api/v1/data/collect/derivatives` | Funding, OI, mark/index price | `ods_market_derivatives` |

The v0.2 OHLCV path has a deterministic API-to-ClickHouse integration test. It uses
a local CCXT-compatible fixture so CI does not depend on an exchange, while the
actual FastAPI, collector, deduplication query, insert, and ClickHouse table remain
real. See [ENGINEERING_SPEC.md](ENGINEERING_SPEC.md) for the evidence boundary.

## Quick start

Requirements:

- Docker with Compose v2
- Network access to the selected exchange

```bash
cp .env.example .env
docker compose up --build -d
curl http://localhost:8000/health
```

The services bind to `127.0.0.1` by default. Do not expose this preview API directly to the internet: it has no authentication or request-level authorization.

Example auditable OHLCV request:

```bash
curl -X POST http://localhost:8000/api/v2/data/collect/ohlcv \
  -H 'Content-Type: application/json' \
  -d '{"symbol":"BTC/USDT","timeframe":"1h","days_back":1,"exchange":"binance"}'
```

Expected response shape:

```json
{
  "collection_id": "c8a4a2a5-6794-4e37-8a22-3358ae7ab6da",
  "ok": true,
  "accepted": true,
  "symbol": "BTC/USDT",
  "timeframe": "1h",
  "exchange": "binance",
  "requested_days_back": 1,
  "rows_fetched": 24,
  "rows_written": 24,
  "duplicate_keys": 0,
  "first_event_time": "2026-08-25T01:00:00Z",
  "last_event_time": "2026-08-26T00:00:00Z",
  "fresh": true,
  "freshness_lag_seconds": 1800,
  "freshness_threshold_seconds": 7200,
  "duration_ms": 321
}
```

`ok` reports whether acquisition and persistence completed. `accepted` additionally
requires the latest candle to be fresh. A repeat request can therefore be accepted
with `rows_written: 0` when every fetched key already exists. `duplicate_keys`
counts fetched keys skipped within the batch or because they already exist.

The legacy `/api/v1/data/collect/ohlcv` response remains available unchanged.

Run the complete smoke script after the containers are healthy:

```bash
./scripts/smoke.sh
```

## Local contract tests

These tests replace all collectors with fakes; they do not contact an exchange, ClickHouse, or Docker.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
```

Run the deterministic API-to-ClickHouse integration closure separately:

```bash
./scripts/integration-check.sh
```

The integration script uses `--pull=never`; required Docker images must already be
present locally. It calls the v2 endpoint twice and asserts that the second call is
an accepted no-op without duplicate rows.

## Project layout

```text
app/                    FastAPI API and request/response contracts
ingestion/cex/          CCXT collectors and ClickHouse inserts
clickhouse/initdb/      Canonical ODS schema
tests/                  Offline and deterministic integration tests
scripts/smoke.sh        API-to-database verification script
scripts/integration-check.sh  Receipt/idempotence closure
compose.yaml            Local-only two-service deployment
compose.integration.yaml  Deterministic CI stack
ENGINEERING_SPEC.md     Evidence, schema, and limitation baseline
```

## Release status

This is a `0.2.0` preview. The OHLCV receipt and idempotence path is covered by
offline tests and a deterministic real-ClickHouse integration closure. A live
exchange smoke test remains environment-dependent. This service is not
production-ready and is not financial advice or trading software.

## Security and contributing

Read [SECURITY.md](SECURITY.md) before deployment and [CONTRIBUTING.md](CONTRIBUTING.md) before opening a change. Never commit `.env`, exchange credentials, bot tokens, or database secrets.

## License

Apache License 2.0. See [LICENSE](LICENSE).
