# Factor Data Service

Factor Data Service is a small, inspectable vertical slice for collecting centralized-exchange market data through a FastAPI API and storing it in ClickHouse.

Version `0.1.0` is a preview release of the data ingestion loop only:

```text
HTTP -> FastAPI -> CCXT -> clickhouse-connect -> ClickHouse ODS tables
```

It deliberately does not include factor computation, strategy generation, backtesting, trading, Airflow, or an agent runtime.

## What is included

| Endpoint | Data | Destination |
| --- | --- | --- |
| `GET /health` | Service health | — |
| `POST /api/v1/data/collect/ohlcv` | Candles | `ods_market_klines` |
| `POST /api/v1/data/collect/ticker` | Latest ticker | `ods_market_tickers` |
| `POST /api/v1/data/collect/orderbook` | Bid/ask levels | `ods_market_orderbooks` |
| `POST /api/v1/data/collect/derivatives` | Funding, OI, mark/index price | `ods_market_derivatives` |

The original project owner validated all four API-to-database paths in the development environment. The open-source extraction did not rerun Docker or exchange requests; see [ENGINEERING_SPEC.md](ENGINEERING_SPEC.md) for the exact evidence boundary and known limitations.

## Quick start

Requirements:

- Docker with Compose v2
- Network access to the selected exchange

```bash
cp .env.example .env
docker compose up --build -d
curl http://localhost:18000/health
```

The services bind to `127.0.0.1` by default. Do not expose this preview API directly to the internet: it has no authentication or request-level authorization.

Example OHLCV request:

```bash
curl -X POST http://localhost:18000/api/v1/data/collect/ohlcv \
  -H 'Content-Type: application/json' \
  -d '{"symbol":"BTC/USDT","timeframe":"1h","days_back":1,"exchange":"binance"}'
```

Expected response shape:

```json
{
  "ok": true,
  "symbol": "BTC/USDT",
  "timeframe": "1h",
  "days_back": 1,
  "exchange": "binance"
}
```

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

## Project layout

```text
app/                    FastAPI API and request/response contracts
ingestion/cex/          CCXT collectors and ClickHouse inserts
clickhouse/initdb/      Canonical ODS schema
tests/                  Offline API contract tests
scripts/smoke.sh        API-to-database verification script
compose.yaml            Local-only two-service deployment
ENGINEERING_SPEC.md     Evidence, schema, and limitation baseline
```

## Release status

This is a `0.1.0` preview: the vertical data path is implemented and owner-validated, while clean-room CI and third-party reproduction remain release follow-ups. It is not production-ready and is not financial advice or trading software.

## Security and contributing

Read [SECURITY.md](SECURITY.md) before deployment and [CONTRIBUTING.md](CONTRIBUTING.md) before opening a change. Never commit `.env`, exchange credentials, bot tokens, or database secrets.

## License

Apache License 2.0. See [LICENSE](LICENSE).

