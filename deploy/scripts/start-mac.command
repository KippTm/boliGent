#!/bin/bash
# Double-click this file on macOS to start boliGent in the background.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
cd "$PROJECT_DIR"

echo "=== boliGent — Starting Copenhagen Apartment Finder ==="

if ! command -v docker >/dev/null 2>&1; then
  echo ""
  echo "Docker is not installed or not running."
  echo "Please install and open Docker Desktop first, then double-click this file again."
  echo "Download: https://www.docker.com/products/docker-desktop/"
  read -r -p "Press Enter to close..."
  exit 1
fi

if [ ! -f "config.yml" ]; then
  cp config.example.yml config.yml
  echo ""
  echo "Created config.yml from config.example.yml!"
  echo "Please open config.yml in TextEdit to add your ntfy topic or Telegram token,"
  echo "then double-click start-mac.command again."
  open -e config.yml || true
  read -r -p "Press Enter to close..."
  exit 0
fi

mkdir -p data

echo "Checking your config.yml..."
docker compose run --rm boligent check-config -c /app/config.yml

echo ""
echo "Sending a test alert to your phone..."
docker compose run --rm boligent test-notify -c /app/config.yml || true

echo ""
echo "Starting boliGent in the background..."
docker compose up -d --build

echo ""
echo "Done! boliGent is now running in the background."
echo "You can close this window safely. To stop it later, double-click stop-mac.command."
read -r -p "Press Enter to close..."
