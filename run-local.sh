#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$PWD"
BACKEND="${1:-go}"
if [[ "$BACKEND" != go && "$BACKEND" != csharp ]]; then
  echo "Usage: ./run-local.sh [go|csharp]" >&2; exit 2
fi
# Prefer an appropriate locally installed Node if the system default is old.
if [[ -d "$HOME/.nvm/versions/node/v24.24.0/bin" ]]; then
  export PATH="$HOME/.nvm/versions/node/v24.24.0/bin:$PATH"
fi
if [[ -x "$ROOT/.tools/dotnet/dotnet" ]]; then
  export PATH="$ROOT/.tools/dotnet:$PATH"
  export DOTNET_CLI_HOME="$ROOT/.tools/dotnet-home"
fi
exec python3 "$ROOT/tests/run_local.py" "$BACKEND"
