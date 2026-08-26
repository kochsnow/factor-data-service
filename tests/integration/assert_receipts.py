import json
from base64 import b64encode
from urllib.request import ProxyHandler, Request, build_opener


opener = build_opener(ProxyHandler({}))


def request_json(url, payload):
    request = Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with opener.open(request, timeout=20) as response:
        return json.load(response)


def clickhouse_scalar(query):
    credentials = b64encode(b"default:integration-password").decode()
    request = Request(
        "http://127.0.0.1:18123/",
        data=query.encode(),
        headers={"Authorization": f"Basic {credentials}"},
        method="POST",
    )
    with opener.open(request, timeout=20) as response:
        return response.read().decode().strip()


payload = {
    "symbol": "BTC/USDT",
    "timeframe": "1h",
    "days_back": 1,
    "exchange": "binance",
}
endpoint = "http://127.0.0.1:18000/api/v2/data/collect/ohlcv"

first = request_json(endpoint, payload)
assert first["ok"] is True, first
assert first["accepted"] is True, first
assert first["fresh"] is True, first
assert first["rows_fetched"] == 24, first
assert first["rows_written"] == 24, first
assert first["duplicate_keys"] == 0, first

second = request_json(endpoint, payload)
assert second["ok"] is True, second
assert second["accepted"] is True, second
assert second["fresh"] is True, second
assert second["rows_fetched"] == 24, second
assert second["rows_written"] == 0, second
assert second["duplicate_keys"] == 24, second
assert second["collection_id"] != first["collection_id"], (first, second)

row_count = clickhouse_scalar("SELECT count() FROM ods_market_klines")
distinct_keys = clickhouse_scalar(
    "SELECT count() FROM ("
    "SELECT symbol, timeframe, exchange, ts FROM ods_market_klines "
    "GROUP BY symbol, timeframe, exchange, ts)"
)
assert row_count == "24", row_count
assert distinct_keys == "24", distinct_keys

print(
    json.dumps(
        {
            "first_rows_written": first["rows_written"],
            "second_rows_written": second["rows_written"],
            "second_duplicate_keys": second["duplicate_keys"],
            "stored_rows": int(row_count),
            "distinct_keys": int(distinct_keys),
        },
        sort_keys=True,
    )
)
