# Security policy

## Supported versions

Only the latest tagged `0.1.x` release receives security fixes during the preview phase.

## Deployment boundary

The API has no authentication. The supplied Compose file binds ClickHouse and the API to `127.0.0.1`; keep those bindings unless an authenticated reverse proxy and network policy are in place.

Do not use default passwords in shared environments. Do not commit `.env`, exchange API credentials, ClickHouse credentials, bot tokens, JWT secrets, or private keys.

Public market-data collection should use credential-free exchange endpoints where possible. If credentials are required, use read-only keys with the smallest possible permissions and no withdrawal capability.

## Reporting a vulnerability

Do not open a public issue containing exploit details or credentials. Contact the repository maintainer through the private security-reporting channel configured on the repository. Include affected version, reproduction steps, impact, and any proposed mitigation.

If a credential is accidentally committed, revoke or rotate it immediately. Deleting the file or commit is not sufficient because Git history, forks, caches, and logs may retain it.

