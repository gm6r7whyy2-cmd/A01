#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../Resources/yordamchi"
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
support="$HOME/Library/Application Support/Yordamchi Desktop"
mkdir -p "$support"
exec >>"$support/launch.log" 2>&1
trap 'osascript -e '\''display alert "Yordamchi ochilmadi" message "Library/Application Support/Yordamchi Desktop/launch.log faylini tekshiring." as critical'\''' ERR
if ! command -v uv >/dev/null; then
  setup="$(mktemp)"
  curl --fail --silent --show-error --location https://astral.sh/uv/0.13.6/install.sh -o "$setup"
  sh "$setup"
  rm -f "$setup"
fi
export UV_PROJECT_ENVIRONMENT="$support/runtime"
extras=(--extra desktop)
if [[ "$(uname -m)" == arm64 && "$(sw_vers -productVersion | cut -d. -f1)" -ge 14 ]]; then
  extras+=(--extra calls)
fi
uv sync --python 3.11 --frozen --no-install-project --no-dev "${extras[@]}"
export PYTHONPATH="$PWD/src"
exec "$UV_PROJECT_ENVIRONMENT/bin/python" -m hermes_personal_agent.cli desktop
