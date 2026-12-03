#!/bin/sh
set -eu
if [ "$#" -ne 1 ] || [ "$1" != desktop-rpc ]; then
  echo 'Usage: desktop-container.sh desktop-rpc' >&2
  exit 2
fi
cd "$(dirname "$0")/.."
exec docker compose exec -T agent /app/.venv/bin/hpa desktop-rpc
