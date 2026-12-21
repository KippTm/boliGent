from __future__ import annotations

import logging
import sys

import click

from boligent import __version__
from boligent.config import ConfigError, load_config
from boligent.http import build_http_client
from boligent.notifiers import build_notifiers
from boligent.runner import run_once, watch_loop
from boligent.sources import SOURCE_REGISTRY
from boligent.store import ListingStore


def _configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)


def _load_or_exit(config_path: str):
    try:
        return load_config(config_path)
    except ConfigError as exc:
        click.echo(f"Error: {exc}", err=True)
        sys.exit(2)


@click.group()
@click.version_option(version=__version__, prog_name="boligent")
def main() -> None:
    """boliGent — Configurable Copenhagen rental apartment finder."""


@main.command()
@click.option(
    "-c",
    "--config",
    "config_path",
    default="config.yml",
    show_default=True,
    help="Path to YAML configuration file.",
)
@click.option(
    "--dry-run",
    is_flag=True,
    help="Fetch and filter listings without writing to SQLite or sending external notifications.",
)
@click.option("-v", "--verbose", is_flag=True, help="Enable debug logging.")
def run(config_path: str, dry_run: bool, verbose: bool) -> None:
    """Run a single scrape, filter, deduplicate, and notify pass (great for systemd/cron)."""
    _configure_logging(verbose)
    cfg = _load_or_exit(config_path)
    summary = run_once(cfg, dry_run=dry_run)

    click.echo(
        f"Summary: fetched={summary.fetched_total} matched={summary.matched_total} "
        f"new_or_dropped={summary.new_or_dropped} alerted={summary.notified_count}"
    )
    for res in summary.source_results:
        status = f"ERROR: {res.error}" if res.error else f"{len(res.listings)} raw"
        click.echo(f"  - {res.source:12s}: {status}")

    if dry_run and summary.matched_listings:
        click.echo("\nMatching listings (dry-run):")
        for item in summary.matched_listings:
            sqm = f"{item.sqm:.0f}m²" if item.sqm else "?m²"
            click.echo(
                f"  [{item.source}] {item.format_price()} | {sqm} | "
                f"{item.format_location()} | {item.url}"
            )


@main.command()
@click.option(
    "-c",
    "--config",
    "config_path",
    default="config.yml",
    show_default=True,
    help="Path to YAML configuration file.",
)
@click.option("-v", "--verbose", is_flag=True, help="Enable debug logging.")
def watch(config_path: str, verbose: bool) -> None:
    """Run continuously on the configured interval (default Docker entrypoint)."""
    _configure_logging(verbose)
    cfg = _load_or_exit(config_path)
    watch_loop(cfg)


@main.command("check-config")
@click.option(
    "-c",
    "--config",
    "config_path",
    default="config.yml",
    show_default=True,
)
def check_config(config_path: str) -> None:
    """Validate your YAML config and print resolved search settings."""
    cfg = _load_or_exit(config_path)
    postcodes = sorted(cfg.search.resolved_postcodes())
    click.echo(f"Config OK: {config_path}")
    click.echo(f"  Max monthly total : {cfg.search.max_price_dkk:,} DKK".replace(",", "."))
    click.echo(f"  Size (m²)         : >= {cfg.search.min_sqm}" + (f" and <= {cfg.search.max_sqm}" if cfg.search.max_sqm else ""))
    click.echo(f"  Postal codes      : {len(postcodes)} codes ({postcodes[0]}..{postcodes[-1]})")
    click.echo(f"  Sources           : {', '.join(cfg.sources.enabled)}")
    click.echo(f"  Poll interval     : {cfg.schedule.poll_interval_seconds}s (±{cfg.schedule.jitter_percent}%)")
    channels = [
        name
        for name, on in (
            ("console", cfg.notifications.console),
            ("ntfy", cfg.notifications.ntfy.enabled),
            ("telegram", cfg.notifications.telegram.enabled),
        )
        if on
    ]
    click.echo(f"  Notifications     : {', '.join(channels) or 'none'}")


@main.command("list-sources")
def list_sources() -> None:
    """List all supported Copenhagen rental sources."""
    for name, cls in SOURCE_REGISTRY.items():
        click.echo(f"{name:12s} | {cls.kind:15s} | {cls.display_name} ({cls.home_url})")


@main.command("test-notify")
@click.option(
    "-c",
    "--config",
    "config_path",
    default="config.yml",
    show_default=True,
)
def test_notify(config_path: str) -> None:
    """Send a test alert to all enabled notification channels."""
    _configure_logging(verbose=False)
    cfg = _load_or_exit(config_path)
    notifiers = build_notifiers(cfg.notifications)
    if not notifiers:
        click.echo("No notification channels are enabled in config.", err=True)
        sys.exit(1)

    failed = False
    with build_http_client(timeout_seconds=15.0) as client:
        for notifier in notifiers:
            try:
                notifier.send_test(client)
                click.echo(f"  [OK] {notifier.name}")
            except Exception as exc:
                click.echo(f"  [FAIL] {notifier.name}: {exc}", err=True)
                failed = True
    if failed:
        sys.exit(1)


@main.command()
@click.option(
    "-c",
    "--config",
    "config_path",
    default="config.yml",
    show_default=True,
)
def stats(config_path: str) -> None:
    """Show SQLite database statistics (seen listings by source)."""
    cfg = _load_or_exit(config_path)
    with ListingStore(cfg.storage.db_path) as store:
        info = store.stats()
    click.echo(f"Database      : {cfg.storage.db_path}")
    click.echo(f"Total seen    : {info['total_seen']}")
    click.echo(f"Last run (UTC): {info['last_run_at'] or 'never'}")
    by_source = info["by_source"]
    if by_source:
        click.echo("By source:")
        for src, cnt in by_source.items():
            click.echo(f"  - {src:12s}: {cnt}")
