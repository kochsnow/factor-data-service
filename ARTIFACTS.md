# Release artifacts v0.2.0

This file is the closure manifest for the v0.2 receipt and freshness release.

## Closure chain

| Stage | Artifact | Contract |
| --- | --- | --- |
| Input | `app/routers/ohlcv_v2.py` | Validated request and structured receipt contract |
| Orchestration | `app/main.py`, `app/config.py` | Router registration and collector construction |
| Acquisition | `ingestion/cex/ohlcv_collector.py` | Timeframe-aware CCXT pagination and UTC event times |
| Acceptance | `OHLCVCollectionReceipt` | Freshness, row counts, duplicate counts, and duration |
| Persistence | `_existing_timestamps`, `store_ohlcv_to_clickhouse` | Existing-key filtering and explicit ClickHouse insert |
| Storage | `clickhouse/initdb/01_market_tables.sql` | Four canonical ODS tables |
| Verification | `tests/`, `scripts/integration-check.sh` | Offline contracts plus deterministic real-ClickHouse closure |
| Reproduction | `Dockerfile`, `compose*.yaml`, `.env.example` | Self-contained local and CI runtimes |
| Governance | `LICENSE`, `SECURITY.md`, `CONTRIBUTING.md`, `CHANGELOG.md` | Public collaboration and release boundary |

## Included claims

- All v0.1 routes remain implemented and the v0.2 OHLCV receipt route is added.
- Each route reaches a concrete Collector and a concrete ClickHouse table.
- v0.2 reports fetched, written, and skipped duplicate keys plus freshness evidence.
- On 2026-08-26, 17 offline tests passed.
- On 2026-08-26, deterministic integration wrote 24 rows on the first request,
  wrote 0 on the repeat request, reported 24 duplicates, and retained 24 distinct
  ClickHouse keys.

## Excluded claims

- Production readiness, profitability, low-latency operation, or uninterrupted ingestion.
- Validation of every CCXT exchange, symbol, or timeframe.
- A successful live Binance request in the deterministic CI run.
- Transactional exclusion of concurrent writers; current deduplication is
  application-level check-before-insert.
- Factor correctness, strategy correctness, backtest correctness, or live-trading safety.
- Agent autonomy or an end-to-end trading loop.

## Export rule

Publish this directory as a new repository with fresh Git history. Do not publish the parent monorepo or reuse its history. Before any public release, rotate credentials that ever appeared in the parent repository and run a dedicated secret scanner against both the export and its new history.
