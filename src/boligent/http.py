from __future__ import annotations

import logging
import time

import httpx

logger = logging.getLogger(__name__)

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "da-DK,da;q=0.9,en;q=0.8",
}


def build_http_client(timeout_seconds: float = 20.0) -> httpx.Client:
    return httpx.Client(
        headers=DEFAULT_HEADERS,
        follow_redirects=True,
        timeout=httpx.Timeout(timeout_seconds),
    )


RETRYABLE_STATUS_CODES = (429, 500, 502, 503, 504)


def get_with_backoff(
    client: httpx.Client,
    url: str,
    *,
    max_attempts: int = 3,
    base_delay_seconds: float = 1.5,
) -> httpx.Response:
    """GET a URL with polite exponential backoff on 429, transient 5xx, and network errors.

    Non-retryable 4xx responses (such as 403 Forbidden or 404 Not Found) fail immediately
    so we never hammer a server that explicitly rejected the request.
    """
    last_exc: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            response = client.get(url)
            if response.status_code in RETRYABLE_STATUS_CODES and attempt < max_attempts:
                retry_after = response.headers.get("Retry-After")
                delay = (
                    float(retry_after)
                    if retry_after and retry_after.isdigit()
                    else base_delay_seconds * (2 ** (attempt - 1))
                )
                logger.warning(
                    "HTTP %s from %s; retrying in %.1fs (attempt %d/%d)",
                    response.status_code,
                    url,
                    delay,
                    attempt,
                    max_attempts,
                )
                time.sleep(min(delay, 30.0))
                continue
            response.raise_for_status()
            return response
        except httpx.RequestError as exc:
            last_exc = exc
            if attempt < max_attempts:
                delay = base_delay_seconds * (2 ** (attempt - 1))
                logger.warning(
                    "Request error for %s (%s); retrying in %.1fs (attempt %d/%d)",
                    url,
                    exc,
                    delay,
                    attempt,
                    max_attempts,
                )
                time.sleep(min(delay, 30.0))
            else:
                raise
    assert last_exc is not None
    raise last_exc
