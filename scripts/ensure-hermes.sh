#!/bin/bash
set -euo pipefail
: "${HERMES_HOME:?Hermes instance path is missing}"
ref=bf0203a794a07aac3ff764972ab9087baa4e4f4e
installer_hash=99cb3691d55019c6973a7acb775a915648666cc24e483ca827a1cdbb3531a674
mkdir -p "$HERMES_HOME"
staging="$(mktemp -d "$HERMES_HOME/.a01-bootstrap.XXXXXXXX")"
trap 'rm -rf -- "$staging"' EXIT
setup_file="$staging/install.sh"
mark() { printf 'A01_SETUP %s %s\n' "$1" "$2"; }
download() {
  local url="$1" target="$2" size last=0 downloader
  curl -fLsS --connect-timeout 15 --speed-limit 1024 --speed-time 45 \
    --max-time 660 --retry 2 --retry-max-time 670 "$url" -o "$target" &
  downloader=$!
  while kill -0 "$downloader" 2>/dev/null; do
    if [[ -f "$target" ]]; then
      size="$(stat -f '%z' "$target" 2>/dev/null || printf '0')"
      if [[ "$size" -ne "$last" ]]; then
        printf 'A01_TRANSFER %s\n' "$size"
        last="$size"
      fi
    fi
    sleep 1
  done
  wait "$downloader"
}

mark start installer
if ! download "https://raw.githubusercontent.com/NousResearch/hermes-agent/$ref/scripts/install.sh" "$setup_file"; then
  download "https://cdn.jsdelivr.net/gh/NousResearch/hermes-agent@$ref/scripts/install.sh" "$setup_file"
fi
printf '%s  %s\n' "$installer_hash" "$setup_file" | /usr/bin/shasum -a 256 -c -
mark done installer

mark start prerequisites
# The A01 launcher has already prepared uv. A pinned archive works on Macs
# where running the system Git would open a Command Line Tools prompt.
command -v uv >/dev/null
command -v tar >/dev/null
mark done prerequisites

mark start repository
source_dir="$HERMES_HOME/hermes-agent"
if [[ -e "$source_dir" && ! -f "$source_dir/.a01-source-$ref" ]]; then
  # Preserve an existing checkout or a partially installed older version.
  source_dir="$HERMES_HOME/hermes-agent-a01-$ref"
fi
if [[ ! -f "$source_dir/.a01-source-$ref" ]]; then
  if [[ -e "$source_dir" ]]; then
    printf 'A01_SETUP_ERROR source-conflict\n' >&2
    exit 1
  fi
  download "https://codeload.github.com/NousResearch/hermes-agent/tar.gz/$ref" "$staging/hermes.tar.gz"
  mkdir "$staging/source"
  tar -xzf "$staging/hermes.tar.gz" --strip-components 1 -C "$staging/source"
  for file in pyproject.toml uv.lock pm/lock.json hermes_cli/_launchers.py; do
    test -s "$staging/source/$file"
  done
  touch "$staging/source/.a01-source-$ref"
  mv "$staging/source" "$source_dir"
fi
mark done repository

args=(--hermes-home "$HERMES_HOME" --dir "$source_dir" --commit "$ref" --non-interactive --skip-computer-use)
# Use Hermes' locked dependencies and CLI. A01 provides the desktop interface.
for stage in venv python-deps config; do
  mark start "$stage"
  /bin/bash "$setup_file" "${args[@]}" --stage "$stage"
  mark done "$stage"
done
mark start publish
python="$(uv python find --no-project 3.14)"
"$python" -I -X utf8 "$source_dir/hermes_cli/_launchers.py" "$HERMES_HOME/bin"
mark done publish
mark start complete
/bin/bash "$setup_file" "${args[@]}" --stage complete
mark done complete
