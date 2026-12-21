from __future__ import annotations

import httpx

from boligent.config import NtfyConfig
from boligent.notifiers.base import BaseNotifier, format_diff_body, format_diff_title
from boligent.store import ListingDiff

_PRIORITY_MAP = {
    "min": 1,
    "low": 2,
    "default": 3,
    "high": 4,
    "urgent": 5,
}


class NtfyNotifier(BaseNotifier):
    name = "ntfy"

    def __init__(self, cfg: NtfyConfig) -> None:
        self.cfg = cfg

    def _post(self, client: httpx.Client, payload: dict) -> None:
        headers: dict[str, str] = {"Content-Type": "application/json"}
        if self.cfg.token:
            headers["Authorization"] = f"Bearer {self.cfg.token}"
        url = self.cfg.server.rstrip("/") + "/"
        resp = client.post(url, json=payload, headers=headers)
        resp.raise_for_status()

    def send_diff(self, client: httpx.Client, diff: ListingDiff) -> None:
        tags = ["house", "money_with_wings"] if diff.kind == "price_drop" else ["house"]
        payload = {
            "topic": self.cfg.topic.strip(),
            "title": format_diff_title(diff),
            "message": format_diff_body(diff),
            "click": diff.listing.url,
            "priority": _PRIORITY_MAP.get(self.cfg.priority, 3),
            "tags": tags,
        }
        self._post(client, payload)

    def send_test(self, client: httpx.Client) -> None:
        payload = {
            "topic": self.cfg.topic.strip(),
            "title": "boliGent test alert",
            "message": "Your ntfy.sh notifications are connected and ready for Copenhagen apartments.",
            "priority": _PRIORITY_MAP.get(self.cfg.priority, 3),
            "tags": ["white_check_mark", "house"],
        }
        self._post(client, payload)
