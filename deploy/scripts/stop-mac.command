#!/bin/bash
# Double-click this file on macOS to stop boliGent.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
cd "$PROJECT_DIR"

echo "=== Stopping boliGent ==="
docker compose down
echo ""
echo "boliGent has been stopped."
read -r -p "Press Enter to close..."
