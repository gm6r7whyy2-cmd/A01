#!/bin/bash
set -euo pipefail
: "${HERMES_HOME:?Hermes instance path is missing}"
ref=bf0203a794a07aac3ff764972ab9087baa4e4f4e
setup_file=$(mktemp)
trap 'rm -f "$setup_file"' EXIT
curl -fsSL "https://raw.githubusercontent.com/NousResearch/hermes-agent/$ref/scripts/install.sh" -o "$setup_file"
/bin/bash "$setup_file" --hermes-home "$HERMES_HOME" --dir "$HERMES_HOME/hermes-agent" --commit "$ref" --non-interactive --skip-computer-use
