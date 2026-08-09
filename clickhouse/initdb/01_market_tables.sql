-- Canonical schema for factor-data-service v0.1.0.
-- This release intentionally contains only the four tables written by the
-- public data-service API.

CREATE DATABASE IF NOT EXISTS default;

-- 将 raw_ohlcv 改为 ods_market_klines
CREATE TABLE IF NOT EXISTS default.ods_market_klines (
  ts DateTime,
  symbol LowCardinality(String),
  open Float64,
  high Float64,
  low Float64,
  close Float64,
  volume Float64,
  exchange LowCardinality(String) DEFAULT 'binance',
  timeframe LowCardinality(String) DEFAULT '1h',
  ingest_ts DateTime DEFAULT now()
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(ts)
ORDER BY (symbol, timeframe, ts);
-- Ticker data (实时价格数据)
CREATE TABLE IF NOT EXISTS default.ods_market_tickers (
  ts DateTime64(3),
  symbol LowCardinality(String),
  last_price Float64,
  bid Float64,
  ask Float64,
  volume Float64,
  quote_volume Float64,
  exchange LowCardinality(String) DEFAULT 'binance',
  ingest_ts DateTime DEFAULT now()
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(ts)
ORDER BY (symbol, ts, exchange);

-- Orderbook data (订单簿深度数据)
CREATE TABLE IF NOT EXISTS default.ods_market_orderbooks (
  ts DateTime64(3),
  symbol LowCardinality(String),
  side LowCardinality(String),  -- 'bid' or 'ask'
  price Float64,
  amount Float64,
  exchange LowCardinality(String) DEFAULT 'binance',
  ingest_ts DateTime DEFAULT now()
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(ts)
ORDER BY (symbol, side, ts, price);

-- Derivatives data (衍生品数据 - 资金费率、持仓量等)
CREATE TABLE IF NOT EXISTS default.ods_market_derivatives (
  ts DateTime64(3),
  symbol LowCardinality(String),
  funding_rate Float64,
  open_interest Float64,
  mark_price Float64,
  index_price Float64,
  exchange LowCardinality(String) DEFAULT 'binance',
  ingest_ts DateTime DEFAULT now()
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(ts)
ORDER BY (symbol, ts, exchange);
