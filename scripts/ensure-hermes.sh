#!/bin/bash
set -euo pipefail
: "${HERMES_HOME:?Hermes instance path is missing}"
ref=bf0203a794a07aac3ff764972ab9087baa4e4f4e
setup_file=$(mktemp)
trap 'rm -f "$setup_file"' EXIT
curl -fsSL "https://raw.githubusercontent.com/NousResearch/hermes-agent/$ref/scripts/install.sh" -o "$setup_file"
source_dir="$HERMES_HOME/hermes-agent"
args=(--hermes-home "$HERMES_HOME" --dir "$source_dir" --commit "$ref" --non-interactive --skip-computer-use)
# Use Hermes' locked dependencies and CLI. A01 provides the desktop interface.
for stage in prerequisites repository venv python-deps config; do
  /bin/bash "$setup_file" "${args[@]}" --stage "$stage"
done
python="$(uv python find --no-project 3.14)"
"$python" -I -X utf8 "$source_dir/hermes_cli/_launchers.py" "$HERMES_HOME/bin"
/bin/bash "$setup_file" "${args[@]}" --stage complete
