#!/usr/bin/env bash
set -euo pipefail

if find . -type f \( -name '.env' -o -name '*.pyc' -o -name '*.p12' -o -name '*.pem' \) -print -quit | grep -q .; then
  echo "release check failed: generated or secret-bearing file type found" >&2
  exit 1
fi

if grep -RIlE \
  --exclude-dir=.git \
  --exclude='release-check.sh' \
  '(AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|[0-9]{8,10}:[A-Za-z0-9_-]{30,}|BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY)' \
  . | grep -q .; then
  echo "release check failed: secret-like content found" >&2
  exit 1
fi

pytest
docker compose config --quiet
docker compose -f compose.integration.yaml config --quiet
