# Release artifacts v0.1.0

This file is the closure manifest for the first open-source release.

## Closure chain

| Stage | Artifact | Contract |
| --- | --- | --- |
| Input | `app/routers/*.py` | Validated Pydantic request models and stable response shapes |
| Orchestration | `app/main.py`, `app/config.py` | Router registration and collector construction |
| Acquisition | `ingestion/cex/*_collector.py` | CCXT fetch for one symbol/request |
| Persistence | Collector `store_*` methods | Two-dimensional rows with explicit ClickHouse columns |
| Storage | `clickhouse/initdb/01_market_tables.sql` | Four canonical ODS tables |
| Verification | `tests/test_api_contract.py`, `scripts/smoke.sh` | Offline contract checks and opt-in API-to-DB smoke checks |
| Reproduction | `Dockerfile`, `compose.yaml`, `.env.example` | Self-contained local runtime |
| Governance | `LICENSE`, `SECURITY.md`, `CONTRIBUTING.md`, `CHANGELOG.md` | Public collaboration and release boundary |

## Included claims

- Four public collection routes are implemented.
- Each route reaches a concrete Collector and a concrete ClickHouse table.
- The original owner validated the four data paths in the development environment.
- Extracted source matches the validated monorepo source at release preparation time.
- The extraction passed 9 offline contract tests, static Compose parsing, source-parity checks, and an obvious-secret-pattern scan on 2026-08-09.

## Excluded claims

- Production readiness, profitability, low-latency operation, or uninterrupted ingestion.
- Validation of every CCXT exchange, symbol, or timeframe.
- Factor correctness, strategy correctness, backtest correctness, or live-trading safety.
- Agent autonomy or an end-to-end trading loop.

## Export rule

Publish this directory as a new repository with fresh Git history. Do not publish the parent monorepo or reuse its history. Before any public release, rotate credentials that ever appeared in the parent repository and run a dedicated secret scanner against both the export and its new history.
