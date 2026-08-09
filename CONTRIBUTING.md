# Contributing

Contributions should preserve the project's narrow data-ingestion boundary.

1. Open an issue describing the exchange, endpoint, schema, or bug.
2. Add or update offline contract tests.
3. Keep Collector column lists aligned with `clickhouse/initdb/01_market_tables.sql`.
4. Run `pytest` locally.
5. If the change touches a live data path, record the exact opt-in smoke test performed without committing credentials or market-data dumps.

Changes to factor calculation, strategy logic, backtesting, or live trading belong in separate projects and will not be accepted into this repository.

By contributing, you agree that your contribution is licensed under Apache-2.0.

