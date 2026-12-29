from __future__ import annotations

import json
import logging
import math
from urllib.parse import urlencode

import httpx
from bs4 import BeautifulSoup

from boligent.config import SearchConfig
from boligent.http import get_with_backoff
from boligent.models import Listing
from boligent.postcodes import extract_postcode
from boligent.sources.base import BaseSource

logger = logging.getLogger(__name__)

_BASE_URL = "https://www.boligportal.dk"
_PAGE_SIZE = 18

_CATEGORY_MAP = {
    "rental_apartment": "apartment",
    "rental_room": "room",
    "rental_house": "house",
    "rental_townhouse": "house",
}


class BoligPortalSource(BaseSource):
    name = "boligportal"
    display_name = "BoligPortal"
    home_url = "https://www.boligportal.dk/lejeboliger/københavn/"
    kind = "portal"

    def fetch(
        self,
        client: httpx.Client,
        search: SearchConfig,
        *,
        max_pages: int = 3,
    ) -> list[Listing]:
        section = "lejligheder" if search.exclude_rooms else "lejeboliger"
        # BoligPortal's `københavn` index already includes Frederiksberg (1800-2000),
        # whereas querying `/frederiksberg/` separately returns 0 results.
        cities = ["k%C3%B8benhavn"]
        listings_by_id: dict[str, Listing] = {}

        for city_slug in cities:
            for page in range(max_pages):
                params: dict[str, int] = {
                    "max_monthly_rent": search.max_price_dkk,
                    "offset": page * _PAGE_SIZE,
                }
                if search.min_sqm > 0:
                    params["min_size_m2"] = int(math.floor(search.min_sqm))

                url = f"{_BASE_URL}/{section}/{city_slug}/?{urlencode(params)}"
                resp = get_with_backoff(client, url)
                page_listings, total_count = self.parse_html(resp.text)
                for item in page_listings:
                    listings_by_id[item.external_id] = item

                if not page_listings or (page + 1) * _PAGE_SIZE >= total_count:
                    break

        return list(listings_by_id.values())

    @classmethod
    def parse_html(cls, html: str) -> tuple[list[Listing], int]:
        soup = BeautifulSoup(html, "html.parser")
        store_tag = soup.find("script", id="store")
        raw_store = store_tag.get_text() if store_tag else ""
        if not raw_store.strip():
            title = soup.title.get_text(strip=True) if soup.title else "unknown"
            logger.warning(
                "BoligPortal page missing <script id='store'> (page title=%r, len=%d) — possible rate-limit or layout change",
                title,
                len(html),
            )
            return [], 0

        data = json.loads(raw_store)
        page_props = data.get("props", {}).get("page_props", {})
        raw_results = page_props.get("results") or []
        total_count = int(page_props.get("result_count") or len(raw_results))

        listings: list[Listing] = []
        for row in raw_results:
            listing = cls._parse_item(row)
            if listing is not None:
                listings.append(listing)
        return listings, total_count

    @classmethod
    def _parse_item(cls, row: dict) -> Listing | None:
        item_id = row.get("id")
        rent_raw = row.get("monthly_rent")
        rel_url = row.get("url")
        if item_id is None or rent_raw is None or not rel_url:
            return None

        features = row.get("features") or {}
        category = str(row.get("category") or "").lower()
        prop_type = _CATEGORY_MAP.get(category, "apartment")
        if features.get("student_only") is True:
            prop_type = "student"

        extra_raw = row.get("monthly_rent_extra_costs")
        aconto = int(round(float(extra_raw))) if extra_raw is not None else None

        postal_raw = row.get("postal_code")
        postal_code = (
            int(postal_raw)
            if postal_raw is not None and str(postal_raw).strip().isdigit()
            else extract_postcode(f"{row.get('city_area') or ''} {row.get('city') or ''}")
        )

        street_parts = [
            str(row.get("street_name") or "").strip(),
            str(row.get("street_number") or "").strip(),
        ]
        address = (
            str(row.get("display_address") or "").strip()
            or " ".join(p for p in street_parts if p)
            or None
        )

        rp_raw = row.get("rental_period")
        if rp_raw is None or rp_raw == 0:
            rental_months = None
            is_unlimited: bool | None = True
        else:
            try:
                rental_months = int(rp_raw)
                is_unlimited = False
            except (TypeError, ValueError):
                rental_months = None
                is_unlimited = None

        images = row.get("images") or []
        image_url = None
        if images and isinstance(images[0], dict):
            image_url = images[0].get("url")
        elif images and isinstance(images[0], str):
            image_url = images[0]

        full_url = rel_url if rel_url.startswith("http") else f"{_BASE_URL}{rel_url}"

        return Listing(
            source=cls.name,
            external_id=str(item_id),
            title=str(row.get("title") or address or f"BoligPortal #{item_id}").strip(),
            url=full_url,
            rent_dkk=int(round(float(rent_raw))),
            aconto_dkk=aconto,
            sqm=float(row["size_m2"]) if row.get("size_m2") is not None else None,
            rooms=float(row["rooms"]) if row.get("rooms") is not None else None,
            postal_code=postal_code,
            city_area=row.get("city_area") or row.get("city"),
            address=address,
            property_type=prop_type,
            rental_period_months=rental_months,
            is_unlimited=is_unlimited,
            available_from=row.get("available_from"),
            pets_allowed=features.get("pet_friendly"),
            balcony=features.get("balcony"),
            elevator=features.get("elevator"),
            furnished=features.get("furnished"),
            image_url=image_url,
            published_at=row.get("advertised_date") or row.get("created"),
        )
