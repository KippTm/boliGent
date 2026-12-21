from __future__ import annotations

import html

import httpx

from boligent.config import TelegramConfig
from boligent.notifiers.base import BaseNotifier, format_diff_title
from boligent.store import ListingDiff


def _format_telegram_html(diff: ListingDiff) -> str:
    item = diff.listing
    heading = html.escape(format_diff_title(diff))
    title = html.escape(item.title)
    price = html.escape(item.format_price())
    if diff.kind == "price_drop" and diff.previous_price_dkk is not None:
        prev = f"{diff.previous_price_dkk:,}".replace(",", ".")
        price += f" <i>(was {prev} kr/md)</i>"

    specs: list[str] = []
    if item.sqm is not None:
        sqm_str = f"{int(item.sqm)}" if item.sqm.is_integer() else f"{item.sqm:.1f}"
        specs.append(f"{sqm_str} m²")
    if item.rooms is not None:
        rooms_str = f"{int(item.rooms)}" if item.rooms.is_integer() else f"{item.rooms:.1f}"
        specs.append(f"{rooms_str} rooms")
    if item.is_unlimited is True:
        specs.append("Unlimited")
    elif item.rental_period_months is not None:
        specs.append(f"{item.rental_period_months} months")

    lines = [
        f"<b>{heading}</b>",
        title,
        f"<b>Price:</b> {price}",
    ]
    if specs:
        lines.append(f"<b>Specs:</b> {html.escape(' · '.join(specs))}")
    lines.append(f"<b>Area:</b> {html.escape(item.format_location())}")
    if item.available_from:
        lines.append(f"<b>Available:</b> {html.escape(item.available_from)}")
    lines.append(f"<b>Source:</b> {html.escape(item.source)}")
    safe_url = html.escape(item.url, quote=True)
    lines.append(f'<a href="{safe_url}">Open listing</a>')
    return "\n".join(lines)


class TelegramNotifier(BaseNotifier):
    name = "telegram"

    def __init__(self, cfg: TelegramConfig) -> None:
        self.cfg = cfg

    def _send_html(self, client: httpx.Client, text: str) -> None:
        url = f"https://api.telegram.org/bot{self.cfg.bot_token.strip()}/sendMessage"
        payload = {
            "chat_id": str(self.cfg.chat_id).strip(),
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": False,
        }
        resp = client.post(url, json=payload)
        resp.raise_for_status()

    def send_diff(self, client: httpx.Client, diff: ListingDiff) -> None:
        self._send_html(client, _format_telegram_html(diff))

    def send_test(self, client: httpx.Client) -> None:
        self._send_html(
            client,
            "<b>boliGent test alert</b>\nYour Telegram bot is connected and ready for Copenhagen apartments.",
        )
