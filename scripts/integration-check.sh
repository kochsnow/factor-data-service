#!/usr/bin/env bash
set -euo pipefail

project_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
compose_file="${project_dir}/compose.integration.yaml"

cleanup() {
  status=$?
  if [[ ${status} -ne 0 ]]; then
    docker compose -f "${compose_file}" logs --no-color || true
  fi
  docker compose -f "${compose_file}" down --volumes --remove-orphans
  return "${status}"
}
trap cleanup EXIT

docker compose -f "${compose_file}" up --build --pull=never --wait
python "${project_dir}/tests/integration/assert_receipts.py"
