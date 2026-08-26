# Factor Data Service v0.2 Validation Report

Validation date: 2026-08-26

## Scope

This report covers the v0.2 OHLCV receipt path only:

```text
POST /api/v2/data/collect/ohlcv
  -> production FastAPI router
  -> production OHLCV collector
  -> existing-key query
  -> ClickHouse insert
  -> freshness and idempotence receipt
```

The deterministic integration fixture replaces only the external exchange response.
It does not replace the service, collector, deduplication code, ClickHouse client, or
ClickHouse server.

## Offline result

Command:

```bash
pytest -q
```

Result: 17 tests passed on Python 3.10. The suite covers legacy v0.1 compatibility,
v0.2 request normalization, stable error masking, new writes, repeat no-op writes,
stale data, empty data, schema alignment, and all existing public routes.

## Integration result

Command:

```bash
./scripts/integration-check.sh
```

Runtime: Python 3.11 service image, ClickHouse 24.3, Docker Compose. The script used
`--pull=never`; all image and dependency layers were local cache hits.

Observed result:

```json
{
  "distinct_keys": 24,
  "first_rows_written": 24,
  "second_duplicate_keys": 24,
  "second_rows_written": 0,
  "stored_rows": 24
}
```

Both API receipts reported `ok=true`, `accepted=true`, and `fresh=true`. The two
requests produced different `collection_id` values. The repeat request did not add
rows, and the final ClickHouse row count equaled the distinct business-key count.

## Evidence boundary

This validates deterministic service-to-database behavior and repeat acceptance. It
does not claim that Binance or any other live exchange was reachable on the test date,
nor does it prove transactional exclusion between concurrent writers. Live exchange
smoke validation remains a separate opt-in operational check.
