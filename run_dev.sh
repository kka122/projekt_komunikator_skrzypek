#!/usr/bin/env bash
# Install runtime dependencies and launch the app from source.
set -euo pipefail
cd "$(dirname "$0")"

python -m pip install -r requirements.txt
python main.py
