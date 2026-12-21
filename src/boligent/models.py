from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass(slots=True)
class Listing:
    """Normalized rental listing returned by every source adapter."""

    source: str
    external_id: str
    title: str
    url: str
    rent_dkk: int
    aconto_dkk: int | None = None
    sqm: float | None = None
    rooms: float | None = None
    postal_code: int | None = None
    city_area: str | None = None
    address: str | None = None
    property_type: str = "apartment"  # apartment, room, house, student, swap, unknown
    rental_period_months: int | None = None  # None means unlimited/unspecified
    is_unlimited: bool | None = None
    available_from: str | None = None
    pets_allowed: bool | None = None
    balcony: bool | None = None
    elevator: bool | None = None
    furnished: bool | None = None
    image_url: str | None = None
    published_at: str | None = None
    scraped_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )

    @property
    def unique_key(self) -> str:
        return f"{self.source}:{self.external_id}"

    def effective_monthly_dkk(self, assumed_missing_aconto: int = 0) -> int:
        """Total monthly cost: rent + aconto (using assumed fallback if aconto is missing)."""
        extra = self.aconto_dkk if self.aconto_dkk is not None else assumed_missing_aconto
        return self.rent_dkk + extra

    @property
    def total_monthly_dkk(self) -> int:
        return self.effective_monthly_dkk(0)

    def format_price(self) -> str:
        rent_str = f"{self.rent_dkk:,}".replace(",", ".")
        if self.aconto_dkk is not None:
            total_str = f"{self.total_monthly_dkk:,}".replace(",", ".")
            aconto_str = f"{self.aconto_dkk:,}".replace(",", ".")
            return f"{total_str} kr/md ({rent_str} + {aconto_str} aconto)"
        return f"{rent_str} kr/md (+ aconto ukendt)"

    def format_location(self) -> str:
        parts: list[str] = []
        if self.address:
            parts.append(self.address)
        area_part = " ".join(
            p for p in [str(self.postal_code) if self.postal_code else "", self.city_area or ""] if p
        )
        if area_part and (not self.address or area_part.lower() not in self.address.lower()):
            parts.append(area_part)
        return ", ".join(parts) if parts else "København"
