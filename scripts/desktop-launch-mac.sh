#!/bin/bash
set -euo pipefail
support="$HOME/Library/Application Support/Yordamchi Desktop"
mkdir -p "$support"
exec >>"$support/launch.log" 2>&1
progress_pid=
setup=
cleanup() {
  if [[ -n "$progress_pid" ]]; then
    kill "$progress_pid" 2>/dev/null || true
    wait "$progress_pid" 2>/dev/null || true
    progress_pid=
  fi
  if [[ -n "$setup" ]]; then rm -f "$setup"; setup=; fi
}
show_error() {
  cleanup
  /usr/bin/osascript -e 'display alert "A01 ochilmadi" message "Internet va disk joyini tekshirib, A01’ni qayta oching. Texnik jurnal: Library/Application Support/Yordamchi Desktop/launch.log" as critical'
}
trap cleanup EXIT
trap show_error ERR
cd "$(dirname "$0")/../Resources/a01"
export PATH="$support/bin:$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
export PYTHONUTF8=1 PYTHONUNBUFFERED=1
export UV_PROJECT_ENVIRONMENT="$support/runtime"
if [[ ! -x "$UV_PROJECT_ENVIRONMENT/bin/python" ]]; then
  /usr/bin/osascript - <<'APPLESCRIPT' &
display dialog "Birinchi ochilishda kerakli qismlar yuklanadi. Internetga ulangan holda kuting." with title "A01 ochilmoqda" buttons {"Yopish"} giving up after 600
APPLESCRIPT
  progress_pid=$!
fi
if ! command -v uv >/dev/null; then
  setup="$(mktemp)"
  curl --fail --silent --show-error --location https://astral.sh/uv/0.13.6/install.sh -o "$setup"
  UV_INSTALL_DIR="$support/bin" UV_NO_MODIFY_PATH=1 sh "$setup"
  rm -f "$setup"
  setup=
fi
extras=(--extra desktop)
if [[ "$(uname -m)" == arm64 && "$(sw_vers -productVersion | cut -d. -f1)" -ge 14 ]]; then
  extras+=(--extra calls)
fi
uv sync --python 3.11 --frozen --no-install-project --no-dev "${extras[@]}"
export PYTHONPATH="$PWD/src"
cleanup
exec "$UV_PROJECT_ENVIRONMENT/bin/python" -m personal_agent.cli desktop
