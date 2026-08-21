#!/usr/bin/env bash
set -euo pipefail

api_url="${DATA_SERVICE_URL:-http://localhost:18000}"

curl -fsS "${api_url}/health"

curl -fsS -X POST "${api_url}/api/v1/data/collect/ohlcv" \
  -H 'Content-Type: application/json' \
  -d '{"symbol":"BTC/USDT","timeframe":"1h","days_back":1,"exchange":"binance"}'

curl -fsS -X POST "${api_url}/api/v1/data/collect/ticker" \
  -H 'Content-Type: application/json' \
  -d '{"symbol":"ETH/USDT","exchange":"binance"}'

curl -fsS -X POST "${api_url}/api/v1/data/collect/orderbook" \
  -H 'Content-Type: application/json' \
  -d '{"symbol":"SOL/USDT","limit":20,"exchange":"binance"}'

curl -fsS -X POST "${api_url}/api/v1/data/collect/derivatives" \
  -H 'Content-Type: application/json' \
  -d '{"symbol":"BTC/USDT:USDT","exchange":"binance"}'

docker compose exec -T clickhouse sh -lc \
  'clickhouse-client --user="$CLICKHOUSE_USER" --password="$CLICKHOUSE_PASSWORD" --query "
    SELECT table, total_rows
    FROM system.tables
    WHERE database = currentDatabase() AND table LIKE '\''ods_market_%'\''
    ORDER BY table
  "'

docker compose exec -T clickhouse sh -lc \
  'clickhouse-client --user="$CLICKHOUSE_USER" --password="$CLICKHOUSE_PASSWORD" --query "
    SELECT '\''ohlcv'\'' AS artifact, count() FROM ods_market_klines
    UNION ALL SELECT '\''ticker'\'', count() FROM ods_market_tickers
    UNION ALL SELECT '\''orderbook'\'', count() FROM ods_market_orderbooks
    UNION ALL SELECT '\''derivatives'\'', count() FROM ods_market_derivatives
  "'

