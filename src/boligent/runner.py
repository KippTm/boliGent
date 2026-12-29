from __future__ import annotations

import logging
import random
import signal
import time
from dataclasses import dataclass, field

import httpx

from boligent.config import AppConfig
from boligent.filters import matches_search
from boligent.http import build_http_client
from boligent.models import Listing
from boligent.notifiers import build_notifiers
from boligent.sources import SourceResult, get_sources
from boligent.store import ListingDiff, ListingStore

logger = logging.getLogger(__name__)

_COOLDOWN_STATUS_CODES = (403, 429)
_RATE_LIMIT_COOLDOWN_SECONDS = 3600.0


@dataclass(slots=True)
class RunSummary:
    fetched_total: int = 0
    matched_total: int = 0
    new_or_dropped: int = 0
    notified_count: int = 0
    seeded_silently: bool = False
    source_results: list[SourceResult] = field(default_factory=list)
    matched_listings: list[Listing] = field(default_factory=list)
    diffs: list[ListingDiff] = field(default_factory=list)


def run_once(
    cfg: AppConfig,
    *,
    dry_run: bool = False,
    skip_sources: set[str] | None = None,
) -> RunSummary:
    """Execute one fault-isolated scrape, filter, deduplicate, and notify cycle."""
    summary = RunSummary()
    skipped = skip_sources or set()
    sources = [s for s in get_sources(list(cfg.sources.enabled)) if s.name not in skipped]
    notifiers = build_notifiers(cfg.notifications)

    with build_http_client(timeout_seconds=cfg.sources.request_timeout_seconds) as client:
        all_raw: list[Listing] = []
        for source in sources:
            try:
                listings = source.fetch(
                    client,
                    cfg.search,
                    max_pages=cfg.sources.max_pages_per_source,
                )
                summary.source_results.append(SourceResult(source=source.name, listings=listings))
                all_raw.extend(listings)
                logger.info("Source %-12s fetched %d listings", source.name, len(listings))
            except Exception as exc:
                status_code = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
                logger.warning("Source %-12s failed (isolated): %s", source.name, exc)
                summary.source_results.append(
                    SourceResult(source=source.name, error=str(exc), status_code=status_code)
                )

        summary.fetched_total = len(all_raw)

        matched: list[Listing] = []
        for item in all_raw:
            ok, _reason = matches_search(item, cfg.search)
            if ok:
                matched.append(item)
        summary.matched_listings = matched
        summary.matched_total = len(matched)

        if dry_run:
            summary.diffs = [ListingDiff(listing=item, kind="new") for item in matched]
            summary.new_or_dropped = len(summary.diffs)
            return summary

        with ListingStore(cfg.storage.db_path) as store:
            was_initialized = store.is_initialized()
            diffs = store.upsert_and_diff(
                matched,
                detect_price_drops=cfg.notifications.notify_on_price_drop,
            )
            store.mark_initialized()

        summary.diffs = diffs
        summary.new_or_dropped = len(diffs)

        if not was_initialized and not cfg.notifications.notify_on_first_run:
            summary.seeded_silently = True
            logger.info(
                "First run seeded %d matching listing(s) silently (notify_on_first_run=false).",
                len(diffs),
            )
            return summary

        for diff in diffs:
            delivered_any = False
            for notifier in notifiers:
                try:
                    notifier.send_diff(client, diff)
                    delivered_any = True
                except Exception as exc:
                    logger.warning("Notifier %s failed for %s: %s", notifier.name, diff.listing.unique_key, exc)
            if delivered_any:
                summary.notified_count += 1

    return summary


def compute_sleep_seconds(base_seconds: int, jitter_percent: int) -> float:
    if jitter_percent <= 0:
        return float(base_seconds)
    spread = base_seconds * (jitter_percent / 100.0)
    return max(10.0, base_seconds + random.uniform(-spread, spread))


def watch_loop(cfg: AppConfig) -> None:
    """Continuously run `run_once` on the configured interval until SIGINT/SIGTERM."""
    stop = False

    def _handle_stop(signum: int, _frame: object) -> None:
        nonlocal stop
        logger.info("Received signal %s; shutting down cleanly.", signum)
        stop = True

    signal.signal(signal.SIGINT, _handle_stop)
    signal.signal(signal.SIGTERM, _handle_stop)

    logger.info(
        "Starting boliGent watch loop (every %ds ±%d%%) across sources: %s",
        cfg.schedule.poll_interval_seconds,
        cfg.schedule.jitter_percent,
        ", ".join(cfg.sources.enabled),
    )

    cooldown_until: dict[str, float] = {}

    while not stop:
        started = time.monotonic()
        active_skips = {name for name, until in cooldown_until.items() if started < until}
        for name in sorted(active_skips):
            remaining_m = max(1, int((cooldown_until[name] - started) / 60))
            logger.info("Source %-12s skipped (cooling down ~%dm after HTTP 403/429)", name, remaining_m)

        summary = run_once(cfg, skip_sources=active_skips)
        now = time.monotonic()
        for res in summary.source_results:
            if res.status_code in _COOLDOWN_STATUS_CODES:
                cooldown_until[res.source] = now + _RATE_LIMIT_COOLDOWN_SECONDS
                logger.warning(
                    "Source %-12s returned HTTP %s; cooling down for %d minutes",
                    res.source,
                    res.status_code,
                    int(_RATE_LIMIT_COOLDOWN_SECONDS // 60),
                )
            elif res.error is None:
                cooldown_until.pop(res.source, None)

        elapsed = now - started
        logger.info(
            "Cycle finished in %.1fs | fetched=%d matched=%d new/dropped=%d alerted=%d",
            elapsed,
            summary.fetched_total,
            summary.matched_total,
            summary.new_or_dropped,
            summary.notified_count,
        )
        if stop:
            break
        sleep_s = compute_sleep_seconds(
            cfg.schedule.poll_interval_seconds,
            cfg.schedule.jitter_percent,
        )
        logger.info("Next check in %.0fs", sleep_s)
        # Sleep in short ticks so SIGTERM stops promptly
        deadline = time.monotonic() + sleep_s
        while not stop and time.monotonic() < deadline:
            time.sleep(min(1.0, max(0.0, deadline - time.monotonic())))
