#!/usr/bin/env bash
# Usage: bash examples/curl.sh photo.jpg [http://localhost:8000]
set -euo pipefail
URL=${2:-http://localhost:8000}
curl -s "$URL/health"; echo
curl -s -F "image=@$1" "$URL/analyze?return_mask=none"; echo
