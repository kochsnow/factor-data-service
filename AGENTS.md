# Repository Guidelines

## Project Structure & Module Organization

- `app/` contains the FastAPI application, settings, and versioned routers.
- `ingestion/cex/` contains synchronous CCXT collectors and ClickHouse inserts.
- `clickhouse/initdb/01_market_tables.sql` is the canonical ODS schema; keep collector table and column lists aligned with it.
- `tests/` contains offline API contract tests that replace collectors with fakes.
- `scripts/` provides the live API-to-ClickHouse smoke test and release checks. `compose.yaml` and `Dockerfile` define the local two-service deployment.

## Build, Test, and Development Commands

Create a Python 3.11 virtual environment and install development dependencies with `pip install -r requirements-dev.txt`. Common commands:

- `make test` runs the pytest suite.
- `make config` validates the Compose file without starting services.
- `make up` builds and starts FastAPI and ClickHouse; `make down` stops them.
- `make smoke` runs the opt-in exchange/API/database smoke checks against the running stack.
- `./scripts/release-check.sh` runs secret-file/content checks, pytest, and Compose validation (the same checks used by CI).

## Coding Style & Naming Conventions

Use Python 3.11, four-space indentation, type annotations, and focused modules. Follow `snake_case` for files, functions, variables, and request fields; use `PascalCase` for classes and Pydantic models. Keep router handlers thin and put exchange/database behavior in collectors. Match existing import grouping and concise docstrings. No formatter or linter is configured, so keep changes readable and run the test/release checks before submitting.

## Testing Guidelines

Use pytest with files named `test_*.py` and functions named `test_*`. Prefer deterministic contract tests that do not contact exchanges, ClickHouse, or Docker; monkeypatch collector builders with fakes as in `tests/test_api_contract.py`. Add coverage for new routes, validation bounds, schema/table names, and failure behavior. Run `pytest` locally, then run `./scripts/release-check.sh` for changes affecting deployment or release artifacts.

## Commit & Pull Request Guidelines

The history uses short, descriptive subjects (for example, `Initial release: factor-data-service v0.1.0`); continue with imperative, scoped summaries. Pull requests should explain the behavior and boundary affected, link the issue, include tests run, and call out any live smoke test performed. Do not include credentials, `.env` files, market-data dumps, or unrelated factor/trading functionality.

## Security & Configuration

Copy `.env.example` to `.env` for local configuration, but never commit it or secrets. Keep Compose ports bound to `127.0.0.1`; the preview API has no authentication. Use non-default ClickHouse passwords and least-privilege, read-only exchange keys when credentials are required. Review `SECURITY.md` before deployment.
