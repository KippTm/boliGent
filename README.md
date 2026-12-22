# boliGent

A lightweight, configurable Python tool for monitoring Copenhagen rental apartments across multiple reputable public portals and direct institutional landlords, with instant **ntfy.sh** and **Telegram** push notifications.

## Features

- **6 verified Copenhagen sources** (fault-isolated — if one site changes or times out, the others keep working):
  - **BoligPortal** (`boligportal`) — Denmark's largest rental portal (includes base rent + aconto, rental period, features)
  - **Heimstaden** (`heimstaden`) — Direct institutional landlord (no middleman paywall)
  - **Balder** (`balder`) — Direct institutional landlord (no middleman paywall)
  - **Kereby** (`kereby`) — Direct institutional landlord in central Copenhagen (no waitlist, no paywall)
  - **EDC Lejebolig** (`edc`) — Major Danish real estate & rental portal
  - **Lejebolig.dk** (`lejebolig`) — Major Danish rental portal
- **Human-friendly YAML configuration** (`config.example.yml`):
  - Default target: **≤ 12,000 DKK/month total (rent + aconto)**, **≥ 50 m²**, **Copenhagen proper + Frederiksberg** (`1000-2000`, `2100`, `2150`, `2200`, `2300`, `2400`, `2450`, `2500` — excluding Brønshøj, Vanløse, and Greater Copenhagen).
  - Built-in noise filters: excludes single rooms (*værelser*), swaps (*byttebolig*), student-only housing (*ungdomsbolig*), and short sublets (`min_rental_months: 12`).
- **Zero spam**: SQLite tracks seen listings (`data/boligent.db`) and alerts only on **new matches** and **price drops**.
- **Two execution modes**:
  - `boligent watch` — long-lived loop with random jitter (default Docker mode, works identically on Windows/macOS/Linux).
  - `boligent run` — single one-shot run (ideal for `systemd.timer` or cron).

---

## Quick Start

### For Non-Technical Users (Windows / macOS / Docker Desktop)

Follow the step-by-step **[Non-Technical Setup Guide](docs/SETUP_GUIDE.md)** (includes double-click starter scripts and 2-minute `ntfy.sh` / Telegram walkthroughs).

### With Docker Compose

```bash
cp config.example.yml config.yml
# Edit config.yml to add your ntfy.sh topic or Telegram bot token + chat_id

docker compose run --rm boligent check-config -c /app/config.yml
docker compose run --rm boligent test-notify -c /app/config.yml
docker compose up -d --build
```

### Local Development with `uv`

```bash
cp config.example.yml config.yml

uv sync
uv run boligent list-sources
uv run boligent check-config -c config.yml
uv run boligent run --dry-run -c config.yml
uv run boligent watch -c config.yml
```

### Linux `systemd` Timer / Service

See **[docs/SYSTEMD_GUIDE.md](docs/SYSTEMD_GUIDE.md)** and the templates in `deploy/systemd/`.

---

## CLI Commands

| Command | Purpose |
|---|---|
| `boligent run [-c config.yml] [--dry-run]` | Run one scrape + filter + notify cycle |
| `boligent watch [-c config.yml]` | Run continuously on the configured schedule |
| `boligent check-config [-c config.yml]` | Validate `config.yml` and show resolved postcodes/channels |
| `boligent test-notify [-c config.yml]` | Send a test message to enabled notification channels |
| `boligent list-sources` | Show all built-in Copenhagen sources |
| `boligent stats [-c config.yml]` | Show SQLite seen-listing counts by source |

---

## Project Layout

```text
boliGent/
├── pyproject.toml              # uv-managed dependencies
├── Dockerfile                  # Multi-stage uv container image (non-root)
├── docker-compose.yml          # One-command container setup
├── config.example.yml          # Commented default config
├── src/boligent/
│   ├── cli.py                  # Click CLI entrypoint
│   ├── config.py               # Pydantic config models & YAML loader
│   ├── postcodes.py            # Postal code range expansion & CPH district mapping
│   ├── models.py               # Normalized Listing dataclass
│   ├── filters.py              # Total cost, m², rooms, postcode, exclusion filters
│   ├── store.py                # SQLite deduplication & price-drop tracking
│   ├── runner.py               # Fault-isolated orchestrator & jittered watch loop
│   ├── sources/                # Independent scraper adapters (6 verified sources)
│   └── notifiers/              # console, ntfy.sh, Telegram
├── deploy/
│   ├── systemd/                # boligent.service, boligent.timer, boligent-daemon.service
│   └── scripts/                # Double-click Windows (.bat) & macOS (.command) launchers
├── docs/
│   ├── SETUP_GUIDE.md          # Non-technical setup guide
│   └── SYSTEMD_GUIDE.md        # Linux systemd guide
└── tests/                      # Unit tests covering all parsers, filters, store, notifiers
```
