from __future__ import annotations

import httpx

from boligent.notifiers.base import BaseNotifier, format_diff_body, format_diff_title
from boligent.store import ListingDiff


class ConsoleNotifier(BaseNotifier):
    name = "console"

    def send_diff(self, client: httpx.Client, diff: ListingDiff) -> None:
        del client
        title = format_diff_title(diff)
        body = format_diff_body(diff)
        print(f"\n=== {title} ===\n{body}\n", flush=True)

    def send_test(self, client: httpx.Client) -> None:
        del client
        print("boliGent test notification (console): OK", flush=True)
