from __future__ import annotations

import json

import httpx
from bs4 import BeautifulSoup

from boligent.config import SearchConfig
from boligent.http import get_with_backoff
from boligent.models import Listing
from boligent.postcodes import extract_postcode
from boligent.sources.base import BaseSource

_BASE_URL = "https://www.edc.dk"


class EdcSource(BaseSource):
    name = "edc"
    display_name = "EDC Lejebolig"
    home_url = "https://www.edc.dk/lejebolig/koebenhavn/"
    kind = "portal"

    def fetch(
        self,
        client: httpx.Client,
        search: SearchConfig,
        *,
        max_pages: int = 3,
    ) -> list[Listing]:
        # Filter to apartments at the URL level when rooms are excluded; otherwise
        # cheapest-first pages are completely filled with single rooms (`Værelse`).
        section = "lejebolig/lejlighed" if search.exclude_rooms else "lejebolig"
        cities = ["koebenhavn", "frederiksberg"]
        listings_by_id: dict[str, Listing] = {}

        for city_slug in cities:
            # Fetch cheapest-first pages (sort=23 uses Danish pagination ?side=N)
            # plus page 1 of default newest order so fresh listings are caught quickly.
            for page in range(1, max_pages + 1):
                url = f"{_BASE_URL}/{section}/{city_slug}/?sort=23&side={page}"
                resp = get_with_backoff(client, url)
                page_listings, total_pages = self.parse_html(resp.text)
                for item in page_listings:
                    listings_by_id[item.external_id] = item
                # Early-stop once cheapest-first page already exceeds search budget
                if (
                    not page_listings
                    or page >= total_pages
                    or min(it.rent_dkk for it in page_listings) > search.max_price_dkk
                ):
                    break

            newest_resp = get_with_backoff(client, f"{_BASE_URL}/{section}/{city_slug}/")
            newest_listings, _ = self.parse_html(newest_resp.text)
            for item in newest_listings:
                listings_by_id[item.external_id] = item

        return list(listings_by_id.values())

    @classmethod
    def parse_html(cls, html: str) -> tuple[list[Listing], int]:
        soup = BeautifulSoup(html, "html.parser")
        for script in soup.find_all("script", type="application/json"):
            raw = script.string or ""
            if "initialCases" not in raw or '"items"' not in raw:
                continue
            try:
                payload = json.loads(raw)
            except json.JSONDecodeError:
                continue
            initial = payload.get("initialCases")
            if not isinstance(initial, dict) or not isinstance(initial.get("items"), list):
                continue

            total_pages = int(initial.get("totalPages") or 1)
            listings: list[Listing] = []
            for row in initial["items"]:
                item = cls._parse_item(row)
                if item is not None:
                    listings.append(item)
            return listings, total_pages

        return [], 0

    @classmethod
    def _parse_item(cls, row: dict) -> Listing | None:
        if row.get("isRented") or row.get("isSold"):
            return None

        case_id = row.get("id") or row.get("caseNumber")
        rent_val = (row.get("rent") or {}).get("value")
        url_path = row.get("urlPath")
        if case_id is None or not rent_val or not url_path:
            return None

        estate_type = str(row.get("estateTypeName") or "Lejlighed").strip()
        lower_type = estate_type.lower()
        if "værelse" in lower_type:
            prop_type = "room"
        elif "ungdom" in lower_type or "studie" in lower_type:
            prop_type = "student"
        elif "villa" in lower_type or "hus" in lower_type or "rækkehus" in lower_type:
            prop_type = "house"
        else:
            prop_type = "apartment"

        zip_raw = str(row.get("zipCode") or "").strip()
        postal_code = int(zip_raw) if zip_raw.isdigit() else extract_postcode(row.get("city"))

        living_val = (row.get("livingArea") or {}).get("value")
        sqm = float(living_val) if living_val not in (None, 0) else None

        rooms_val = (row.get("rooms") or {}).get("value")
        rooms = float(rooms_val) if rooms_val not in (None, 0) else None

        address = str(row.get("address") or "").strip() or None
        city = str(row.get("city") or "").strip() or None
        title = f"{estate_type} — {address}" if address else f"{estate_type} i {city or 'København'}"

        full_url = url_path if url_path.startswith("http") else f"{_BASE_URL}{url_path}"

        return Listing(
            source=cls.name,
            external_id=str(case_id),
            title=title,
            url=full_url,
            rent_dkk=int(round(float(rent_val))),
            aconto_dkk=None,
            sqm=sqm,
            rooms=rooms,
            postal_code=postal_code,
            city_area=city,
            address=address,
            property_type=prop_type,
        )
