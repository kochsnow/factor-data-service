# Issues Encountered

| Issue | Cause | Resolution |
| --- | --- | --- |
| Host port 8000 was unavailable | Docker Desktop already occupied the host port. | Changed the mapping to `127.0.0.1:18000:8000` and used port 18000 in the smoke commands. |
| Collection endpoints returned HTTP 500 | The container could resolve Binance but direct TLS access to `api.binance.com` was interrupted. | Configured the optional `CEX_HTTPS_PROXY` setting and mapped `host.docker.internal` in Compose. |
| Proxy environment variables did not affect CCXT | CCXT's requests session disables environment proxy lookup. | Passed the proxy explicitly as CCXT's `httpsProxy` option. |
| Initial local pytest collection rejected `.env` variables | Pydantic Settings treated Compose-only variables as extra fields. | Switched to `SettingsConfigDict(..., extra="ignore")`. |
| ClickHouse count was greater than one request | The endpoint was run repeatedly during verification. | Reported the observed count (48) and timestamp range instead of presenting it as a single-call row count. |
