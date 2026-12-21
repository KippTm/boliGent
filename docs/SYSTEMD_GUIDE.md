# Linux `systemd` Deployment Guide

`boliGent` supports two clean ways to run automatically on Linux:

1. **Recommended: One long-lived container (`boligent watch`)** — zero per-run container startup overhead, built-in jittered polling (`poll_interval_seconds` in `config.yml`).
2. **Stateless timer (`systemd.timer` + `boligent run`)** — starts a fresh container (or `uv run`) on a schedule, logs cleanly to `journalctl`, uses zero idle RAM between runs.

---

## Prerequisites

1. Build (or pull) the Docker image:
   ```bash
   docker build -t boligent:latest .
   ```
2. Place your `config.yml` and an empty `data/` folder in a stable directory, e.g. `~/boligent`:
   ```bash
   mkdir -p ~/boligent/data
   cp config.example.yml ~/boligent/config.yml
   # Edit ~/boligent/config.yml with your ntfy/Telegram settings
   ```
3. Verify your config and notifications:
   ```bash
   docker run --rm \
     -v ~/boligent/config.yml:/app/config.yml:ro \
     -v ~/boligent/data:/app/data \
     boligent:latest check-config -c /app/config.yml

   docker run --rm \
     -v ~/boligent/config.yml:/app/config.yml:ro \
     -v ~/boligent/data:/app/data \
     boligent:latest test-notify -c /app/config.yml
   ```

---

## Option A: `systemd.timer` (Periodic One-Shot Runs)

Copy the provided templates into your user systemd directory:

```bash
mkdir -p ~/.config/systemd/user
cp deploy/systemd/boligent.service ~/.config/systemd/user/
cp deploy/systemd/boligent.timer ~/.config/systemd/user/
```

Enable and start the timer:

```bash
systemctl --user daemon-reload
systemctl --user enable --now boligent.timer
```

Check timer status and logs:

```bash
systemctl --user list-timers boligent.timer
journalctl --user -u boligent.service -f
```

### Want to run every 1 minute?

The default `boligent.timer` runs every **5 minutes** (`OnUnitActiveSec=5min` + `RandomizedDelaySec=30s`) to avoid rate limits or IP blocks from rental portals.

If you explicitly want 1-minute checks, edit `~/.config/systemd/user/boligent.timer`:

```ini
[Timer]
OnBootSec=30s
OnUnitActiveSec=1min
RandomizedDelaySec=10s
```

Then reload:
```bash
systemctl --user daemon-reload
```

*(Note: `OnUnitActiveSec` waits until the previous run finishes before counting the next interval, so overlapping runs never pile up.)*

### Running without Docker (directly via `uv`)

If you'd rather skip Docker on Linux, uncomment the `WorkingDirectory` and `uv run` lines in `deploy/systemd/boligent.service` and comment out the `docker run` `ExecStart` line.

---

## Option B: Long-Lived `systemd` Service (`boligent watch`)

```bash
mkdir -p ~/.config/systemd/user
cp deploy/systemd/boligent-daemon.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now boligent-daemon.service
journalctl --user -u boligent-daemon.service -f
```

To allow user services to run even when you are not logged into a desktop session:
```bash
loginctl enable-linger "$USER"
```
