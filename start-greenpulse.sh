#!/usr/bin/env sh
# macOS / Linux: то же, что Start-GreenPulse.cmd на Windows.
cd "$(dirname "$0")"
if [ -x ".venv/bin/python" ]; then exec .venv/bin/python start_greenpulse.py "$@"; fi
if command -v python3.12 >/dev/null 2>&1; then exec python3.12 start_greenpulse.py "$@"; fi
exec python3 start_greenpulse.py "$@"
