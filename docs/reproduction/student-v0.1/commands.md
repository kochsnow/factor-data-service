# Reproduction Commands

Commands were run in this order from a clean checkout:

```bash
git clone https://github.com/ZOT-217/factor-data-service.git
cd factor-data-service
git checkout 284e5a1e99b62463c15efe9af958e4f227b66499
cp .env.example .env
# Set CEX_HTTPS_PROXY for the local host proxy when direct exchange access fails.

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest -q

docker compose up --build -d
docker compose ps

curl -fsS http://127.0.0.1:18000/health
curl -fsS -X POST http://127.0.0.1:18000/api/v1/data/collect/ohlcv \
  -H 'Content-Type: application/json' \
  -d '{"symbol":"BTC/USDT","timeframe":"1h","days_back":1,"exchange":"binance"}'

docker compose exec -T clickhouse sh -lc \
  'clickhouse-client --user="$CLICKHOUSE_USER" --password="$CLICKHOUSE_PASSWORD" \
   --query "SELECT symbol, timeframe, count(), min(ts), max(ts)\n+            FROM ods_market_klines\n+            WHERE symbol = '\''BTCUSDT'\'' AND timeframe = '\''1h'\''\n+            GROUP BY symbol, timeframe"'
```

The checked-in `scripts/smoke.sh` runs the complete API-to-ClickHouse smoke path.
