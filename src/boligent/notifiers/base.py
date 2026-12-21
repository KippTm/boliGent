from __future__ import annotations

from abc import ABC, abstractmethod

import httpx

from boligent.store import ListingDiff


def format_diff_title(diff: ListingDiff) -> str:
    listing = diff.listing
    prefix = "Price drop" if diff.kind == "price_drop" else "New apartment"
    area = str(listing.postal_code) if listing.postal_code else (listing.city_area or "CPH")
    return f"{prefix} ({area}): {listing.total_monthly_dkk:,} kr".replace(",", ".")


def format_diff_body(diff: ListingDiff) -> str:
    item = diff.listing
    lines = [item.title]

    price_line = f"Price: {item.format_price()}"
    if diff.kind == "price_drop" and diff.previous_price_dkk is not None:
        prev = f"{diff.previous_price_dkk:,}".replace(",", ".")
        price_line += f" (was {prev} kr/md)"
    lines.append(price_line)

    specs: list[str] = []
    if item.sqm is not None:
        sqm_str = f"{int(item.sqm)}" if item.sqm.is_integer() else f"{item.sqm:.1f}"
        specs.append(f"{sqm_str} m²")
    if item.rooms is not None:
        rooms_str = f"{int(item.rooms)}" if item.rooms.is_integer() else f"{item.rooms:.1f}"
        specs.append(f"{rooms_str} rooms")
    if item.is_unlimited is True:
        specs.append("Unlimited lease")
    elif item.rental_period_months is not None:
        specs.append(f"{item.rental_period_months} months")
    if specs:
        lines.append("Size: " + " · ".join(specs))

    lines.append(f"Area: {item.format_location()}")
    if item.available_from:
        lines.append(f"Available: {item.available_from}")
    lines.append(f"Source: {item.source}")
    lines.append(item.url)
    return "\n".join(lines)


class BaseNotifier(ABC):
    name: str

    @abstractmethod
    def send_diff(self, client: httpx.Client, diff: ListingDiff) -> None:
        """Deliver a single listing alert."""

    @abstractmethod
    def send_test(self, client: httpx.Client) -> None:
        """Deliver a test alert to verify credentials and connectivity."""
