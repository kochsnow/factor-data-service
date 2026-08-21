# Environment

- OS: macOS 26.3 (Darwin 25.3.0, arm64)
- Docker: Docker 29.1.3; Docker Compose v5.0.1
- Python: 3.14.2 on the reproduction host; the service image uses Python 3.11 as defined by `Dockerfile`.
- Repository: `https://github.com/ZOT-217/factor-data-service.git`
- Commit: `284e5a1e99b62463c15efe9af958e4f227b66499` (`fix: use local port 18000 && enable proxy`)
- API address: `http://127.0.0.1:18000` (host port `18000` maps to container port `8000`)
- Services: ClickHouse on `127.0.0.1:8123`; `data-service` healthy in Docker Compose.
- Proxy: used. `CEX_HTTPS_PROXY` points to the host proxy through `host.docker.internal`; no credentials are recorded here.

Secrets, passwords, tokens, and the contents of `.env` are intentionally excluded.
