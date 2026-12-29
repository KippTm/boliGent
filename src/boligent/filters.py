from __future__ import annotations

import re

from boligent.config import SearchConfig
from boligent.models import Listing

_ENGLISH_ROOM_RE = re.compile(
    r"(?:"
    r"(?<!\d)(?<!\d-)(?<!\d )\broom\s+(?:available|for\s+rent|to\s+rent)\b"
    r"|\broom\s+in\s+(?:a\s+)?shared\b"
    r"|^\s*(?:(?:a|bright|nice|cozy|cosy|large|small|spacious|quiet|sunny|furnished|unfurnished|big|lovely)\s+){0,2}room\s+in\b"
    r"|\b(?:single|private|shared)\s+room\b"
    r"|\b(?:roommate|flatmate|flatshare|room\s*share)\b"
    r")",
    re.IGNORECASE,
)


def matches_search(listing: Listing, cfg: SearchConfig) -> tuple[bool, str | None]:
    """Evaluate a listing against SearchConfig.

    Returns (True, None) on match or (False, reason) on rejection.
    """
    # 1. Total monthly price (rent + aconto)
    total_price = listing.effective_monthly_dkk(cfg.assumed_aconto_when_missing_dkk)
    if total_price > cfg.max_price_dkk:
        return False, f"price {total_price} > {cfg.max_price_dkk}"

    # 2. Size in square meters
    if listing.sqm is not None:
        if listing.sqm < cfg.min_sqm:
            return False, f"sqm {listing.sqm} < {cfg.min_sqm}"
        if cfg.max_sqm is not None and listing.sqm > cfg.max_sqm:
            return False, f"sqm {listing.sqm} > {cfg.max_sqm}"
    elif cfg.min_sqm > 0:
        return False, "sqm unknown"

    # 3. Rooms
    if cfg.min_rooms is not None and listing.rooms is not None and listing.rooms < cfg.min_rooms:
        return False, f"rooms {listing.rooms} < {cfg.min_rooms}"
    if cfg.max_rooms is not None and listing.rooms is not None and listing.rooms > cfg.max_rooms:
        return False, f"rooms {listing.rooms} > {cfg.max_rooms}"

    # 4. Postal code
    allowed_postcodes = cfg.resolved_postcodes()
    if listing.postal_code is None:
        if not cfg.include_unknown_postcode:
            return False, "postal code unknown"
    elif listing.postal_code not in allowed_postcodes:
        return False, f"postal code {listing.postal_code} not in allowed set"

    # 5. Property type exclusions
    if cfg.exclude_rooms:
        if listing.property_type == "room":
            return False, "room excluded"
        if _ENGLISH_ROOM_RE.search(listing.title):
            return False, "room excluded (English title)"
    if cfg.exclude_swaps and listing.property_type == "swap":
        return False, "swap excluded"
    if cfg.exclude_student_housing and listing.property_type == "student":
        return False, "student housing excluded"

    # 6. Rental period
    if cfg.unlimited_only and listing.is_unlimited is False:
        return False, "fixed-term lease excluded (unlimited_only)"
    if (
        cfg.min_rental_months is not None
        and listing.rental_period_months is not None
        and listing.rental_period_months < cfg.min_rental_months
    ):
        return False, f"rental period {listing.rental_period_months}m < {cfg.min_rental_months}m"

    # 7. Keyword exclusions (word-boundary aware for short words, substring for Danish compounds)
    searchable_text = f"{listing.title} {listing.address or ''}".lower()
    for kw in cfg.exclude_keywords:
        cleaned = kw.strip().lower()
        if not cleaned:
            continue
        if cleaned == "værelse":
            # Avoid rejecting "2-værelses lejlighed" / "2 værelse"; reject standalone room listings
            if re.search(
                r"(?<!\d)(?<!\d-)(?<!\d )\bværelse\b|enkeltværelse|klubværelse|deleværelse",
                searchable_text,
            ):
                return False, f"excluded keyword {cleaned!r}"
        elif cleaned in searchable_text:
            return False, f"excluded keyword {cleaned!r}"

    # 8. Optional amenities (best-effort unless strict_amenities=True)
    for field_name, required in (
        ("pets_allowed", cfg.pets_allowed),
        ("balcony", cfg.balcony),
        ("elevator", cfg.elevator),
    ):
        if required is None:
            continue
        actual = getattr(listing, field_name)
        if actual is None:
            if cfg.strict_amenities:
                return False, f"{field_name} unknown (strict)"
        elif actual is not required:
            return False, f"{field_name}={actual} != {required}"

    return True, None
