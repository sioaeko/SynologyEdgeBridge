#!/bin/sh
set -eu

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
VERSION="${1:-1.1.0-105}"
PYTHON="${PYTHON:-python3}"
exec "$PYTHON" "$ROOT/tools/build_spk.py" --root "$ROOT" --version "$VERSION"
