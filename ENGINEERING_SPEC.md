# Data Service 闭环工程规范与验证基线（v3.0）

本文定义 `data-service` 第一版可开源垂直闭环的事实边界、接口契约、存储契约和验证证据。它替代旧版规范中与真实实现不一致的表名和字段描述。

## 1. 发布结论

`data-service` 已完成并由项目所有者在原开发环境验证以下闭环：

```text
HTTP request
  -> FastAPI router
  -> CCXT collector
  -> clickhouse-connect insert
  -> ClickHouse ODS table
  -> {"ok": true, ...}
```

2026-08-09 的开源剥离只做静态核对，没有重新启动 Docker，也没有重复执行交易所请求。开源 artifact 位于：

```text
open-source/factor-data-service/
```

## 2. 已验证范围

| 能力 | HTTP 入口 | Collector | ClickHouse 表 | 状态 |
| --- | --- | --- | --- | --- |
| 健康检查 | `GET /health` | 无 | 无 | 已验证 |
| OHLCV | `POST /api/v1/data/collect/ohlcv` | `OHLCVCollector` | `ods_market_klines` | 已验证 |
| Ticker | `POST /api/v1/data/collect/ticker` | `TickerCollector` | `ods_market_tickers` | 已验证 |
| Order book | `POST /api/v1/data/collect/orderbook` | `OrderBookCollector` | `ods_market_orderbooks` | 已验证 |
| Derivatives | `POST /api/v1/data/collect/derivatives` | `DerivativesCollector` | `ods_market_derivatives` | 已验证 |

这里的“已验证”表示项目所有者已在原开发环境完成 API-to-DB 验证。它不是本次开源剥离重新跑出的 CI 结论。

## 3. 明确不在 v0.1.0 范围内

- `factor-service`、dbt 因子计算和因子查询 API。
- Airflow 调度、自动补数和数据缺口修复。
- NanoClaw、Freqtrade、策略生成或交易执行。
- Agent 反思/记忆闭环。
- 生产级认证、租户隔离、限流、审计和高可用。
- 非 Binance 交易所的验证承诺。

因此 v0.1.0 是“市场数据采集与落库闭环”，不是“完整量化交易闭环”。

## 4. 运行契约

### 4.1 环境变量

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `CLICKHOUSE_HOST` | `clickhouse` | ClickHouse 主机名 |
| `CLICKHOUSE_PORT` | `8123` | HTTP 端口 |
| `CLICKHOUSE_USER` | `default` | 用户名 |
| `CLICKHOUSE_PASSWORD` | 空 | 密码；共享部署必须设置 |
| `CLICKHOUSE_DATABASE` | `default` | 数据库 |
| `DATA_SERVICE_DEFAULT_EXCHANGE` | `binance` | 默认 CCXT exchange id |
| `DATA_SERVICE_DEFAULT_TIMEFRAME` | `1h` | OHLCV 默认粒度 |
| `DATA_SERVICE_DEFAULT_DAYS_BACK` | `7` | OHLCV 默认回看天数 |
| `CEX_ENABLE_RATE_LIMIT` | `true` | 开启 CCXT 内置限速 |
| `CEX_TIMEOUT_MS` | `30000` | 交易所请求超时 |

公开行情端点通常不需要交易所 API Key。若目标交易所需要认证，可使用 `<EXCHANGE>_API_KEY`、`<EXCHANGE>_API_SECRET` 和 `<EXCHANGE>_PASSPHRASE`，不得提交真实值。

### 4.2 API 契约

健康检查：

```bash
curl http://localhost:18000/health
```

```json
{"status":"ok","service":"data-service"}
```

OHLCV（已验证基线是 Binance、`BTC/USDT`、`1h`）：

```bash
curl -X POST http://localhost:18000/api/v1/data/collect/ohlcv \
  -H 'Content-Type: application/json' \
  -d '{"symbol":"BTC/USDT","timeframe":"1h","days_back":1,"exchange":"binance"}'
```

Ticker：

```bash
curl -X POST http://localhost:18000/api/v1/data/collect/ticker \
  -H 'Content-Type: application/json' \
  -d '{"symbol":"ETH/USDT","exchange":"binance"}'
```

Order book：

```bash
curl -X POST http://localhost:18000/api/v1/data/collect/orderbook \
  -H 'Content-Type: application/json' \
  -d '{"symbol":"SOL/USDT","limit":20,"exchange":"binance"}'
```

Derivatives：

```bash
curl -X POST http://localhost:18000/api/v1/data/collect/derivatives \
  -H 'Content-Type: application/json' \
  -d '{"symbol":"BTC/USDT:USDT","exchange":"binance"}'
```

四个采集端点成功时均返回 `ok: true`，同时回显核心请求参数；Collector 内部失败会返回 `ok: false`，未捕获异常会映射为 HTTP 500。

## 5. 存储契约

开源版唯一规范 DDL 是：

```text
open-source/factor-data-service/clickhouse/initdb/01_market_tables.sql
```

不要使用旧 `schemas/ods/` 目录中另一套实验性表结构验证本闭环。

### 5.1 表与写入形态

| 表 | 一次成功调用的写入形态 | 关键字段 |
| --- | --- | --- |
| `ods_market_klines` | 多根 K 线、多行 | `ts,symbol,open,high,low,close,volume,exchange,timeframe,ingest_ts` |
| `ods_market_tickers` | 一行 | `ts,symbol,last_price,bid,ask,volume,quote_volume,exchange,ingest_ts` |
| `ods_market_orderbooks` | 每个 bid/ask 档位一行 | `ts,symbol,side,price,amount,exchange,ingest_ts` |
| `ods_market_derivatives` | 一行 | `ts,symbol,funding_rate,open_interest,mark_price,index_price,exchange,ingest_ts` |

Order book 不是 `bids_prices` / `asks_prices` 数组模型；例如请求 `limit=20` 时，正常情况下会写入约 20 行 bid 和 20 行 ask。

### 5.2 规范化行为

- `symbol.replace('/', '')` 会将 `BTC/USDT` 存为 `BTCUSDT`。
- 衍生品符号中的结算后缀会保留；`BTC/USDT:USDT` 存为 `BTCUSDT:USDT`。
- OHLCV 的 `ts` 当前为 `DateTime`；另外三张表为 `DateTime64(3)`。
- Collector 使用二维行数组并显式传入 `column_names` 写入 ClickHouse。

## 6. API-to-DB 验证查询

```sql
SELECT symbol, timeframe, count(), min(ts), max(ts)
FROM ods_market_klines
GROUP BY symbol, timeframe;

SELECT symbol, last_price, bid, ask, ingest_ts
FROM ods_market_tickers
ORDER BY ts DESC
LIMIT 5;

SELECT symbol, side, count() AS levels, min(price), max(price)
FROM ods_market_orderbooks
WHERE ts = (SELECT max(ts) FROM ods_market_orderbooks)
GROUP BY symbol, side;

SELECT symbol, funding_rate, open_interest, mark_price, index_price
FROM ods_market_derivatives
ORDER BY ts DESC
LIMIT 5;
```

## 7. v0.1.0 合格标准

- [x] `/health` 返回服务状态。
- [x] 四个 Router 已实现并由项目所有者完成原环境验证。
- [x] 四个 Collector 均形成“抓取 + 显式列写入”的完整路径。
- [x] 四张 canonical ODS 表与 Collector 的表名、列名一致。
- [x] 提供自包含 Dockerfile、Compose、环境变量示例和验证脚本。
- [x] 提供不访问网络/数据库的 API 契约单元测试。
- [x] 2026-08-09 开源剥离静态验收：9 个离线契约测试通过，Compose 配置解析通过，secret-like 扫描通过。
- [ ] 在独立公开仓库的 CI 中执行契约测试。
- [ ] 由第三方按 README 从零复现 API-to-DB smoke test。

最后两项是 v0.1.0 发布后的可复现性证据，不影响当前代码被标记为 preview release，但在完成前不应宣称 production-ready。

## 8. 已知限制

- HTTP API 当前无认证；Compose 只绑定 `127.0.0.1`，不要直接暴露公网。
- OHLCV 分页逻辑以 1 小时 K 线估算批次数；其他 timeframe 尚未进入验证矩阵。
- Collector 使用 naive `datetime`；容器环境应保持 UTC，跨时区部署需先补充显式 UTC 规范化测试。
- Collector 为同步实现，请求期间会占用 FastAPI worker。
- 多个批量函数调用了未 `await` 的 `asyncio.sleep`；v0.1.0 公共 HTTP API 不调用这些批量函数。
- 交易所字段可为 `null`，部分 Collector 会回退为 `0.0`；下游必须区分“真实零值”和“缺失回退”。
- 当前返回值只说明 Collector 是否报告成功，不返回实际写入行数或数据库 commit id。
- `Settings` 仍使用 Pydantic v2 已弃用的 class-based `Config`，升级 Pydantic v3 前需要迁移。

## 9. 开源安全边界

只发布 `open-source/factor-data-service/` 导出的新仓库，不要把整个 monorepo 或其 Git 历史改为公开。当前 monorepo 的历史曾包含密钥形态配置，必须先轮换相关凭据；仅从工作树删除文件不能清除 Git 历史。
