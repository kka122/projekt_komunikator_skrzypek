#!/usr/bin/env bash
# Build a single standalone executable into ./dist
set -euo pipefail
cd "$(dirname "$0")"

python -m pip install -r requirements-dev.txt
pyinstaller --noconfirm komunikator.spec

echo
echo "Done. Executable is in: dist/Komunikator"
echo "Run it next to a .env file, or enter the DB connection string on first launch."
