from __future__ import annotations

import math
import re
from urllib.parse import urlencode

import httpx
from bs4 import BeautifulSoup

from boligent.config import SearchConfig
from boligent.http import get_with_backoff
from boligent.models import Listing
from boligent.postcodes import extract_postcode
from boligent.sources.base import BaseSource

_BASE_URL = "https://www.lejebolig.dk"
_ID_RE = re.compile(r"/lejebolig/(\d+)/")
_DIGITS_RE = re.compile(r"(\d[\d.]*)")
_MONTHS_RE = re.compile(r"(\d+)\s*(?:mdr|måned)", re.IGNORECASE)


def _parse_period(text: str) -> tuple[int | None, bool | None]:
    lower = text.strip().lower()
    if not lower:
        return None, None
    if "ubegrænset" in lower:
        return None, True
    if "under 1 år" in lower:
        return 6, False
    if "1 år og mere" in lower or "mere end 1 år" in lower:
        return 12, False
    match = _MONTHS_RE.search(lower)
    if match:
        return int(match.group(1)), False
    return None, None


class LejeboligSource(BaseSource):
    name = "lejebolig"
    display_name = "Lejebolig.dk"
    home_url = "https://www.lejebolig.dk/lejeboliger/koebenhavn"
    kind = "portal"

    def fetch(
        self,
        client: httpx.Client,
        search: SearchConfig,
        *,
        max_pages: int = 3,
    ) -> list[Listing]:
        cities = ["koebenhavn", "frederiksberg"]
        listings_by_id: dict[str, Listing] = {}

        for city_slug in cities:
            for page in range(1, max_pages + 1):
                params: dict[str, int] = {"maxPrice": search.max_price_dkk}
                if search.min_sqm > 0:
                    params["minArea"] = int(math.floor(search.min_sqm))
                if page > 1:
                    params["page"] = page

                url = f"{_BASE_URL}/lejeboliger/{city_slug}?{urlencode(params)}"
                resp = get_with_backoff(client, url)
                page_listings = self.parse_html(resp.text)
                new_on_page = 0
                for item in page_listings:
                    if item.external_id not in listings_by_id:
                        listings_by_id[item.external_id] = item
                        new_on_page += 1
                if new_on_page == 0:
                    break

        return list(listings_by_id.values())

    @classmethod
    def parse_html(cls, html: str) -> list[Listing]:
        soup = BeautifulSoup(html, "html.parser")
        listings: list[Listing] = []
        seen: set[str] = set()

        for card in soup.select(".lease-item-inner"):
            # Skip signup-bait dummy placeholder cards
            if card.get("aria-hidden") == "true":
                continue

            link = card.find("a", href=_ID_RE)
            if not link:
                continue
            href = str(link["href"])
            id_match = _ID_RE.search(href)
            if not id_match:
                continue
            ext_id = id_match.group(1)
            if ext_id in seen:
                continue

            title_el = card.select_one(".lease-description h2")
            title = (
                title_el.get_text(" ", strip=True)
                if title_el
                else str(link.get("aria-label") or f"Lejebolig #{ext_id}").strip()
            )

            sub_el = card.select_one(".lease-sub-header")
            sub_text = sub_el.get_text(" ", strip=True) if sub_el else ""

            rent_el = card.select_one(".rent")
            if not rent_el:
                continue
            rent_match = _DIGITS_RE.search(rent_el.get_text(" ", strip=True))
            if not rent_match:
                continue
            rent_dkk = int(rent_match.group(1).replace(".", ""))

            sqm: float | None = None
            rooms: float | None = None
            rental_months: int | None = None
            is_unlimited: bool | None = None

            for spec in card.select(".lease-spec"):
                img = spec.find("img")
                img_src = str(img.get("src") or "").lower() if img else ""
                span = spec.find("span")
                val_text = span.get_text(" ", strip=True) if span else ""
                if "areal" in img_src:
                    m = _DIGITS_RE.search(val_text)
                    if m:
                        sqm = float(m.group(1).replace(".", ""))
                elif "vaerelser" in img_src:
                    m = _DIGITS_RE.search(val_text)
                    if m:
                        rooms = float(m.group(1).replace(".", ""))
                elif "periode" in img_src:
                    rental_months, is_unlimited = _parse_period(val_text)

            lower_sub = sub_text.lower()
            if lower_sub.startswith("værelse"):
                prop_type = "room"
            elif "ungdomsbolig" in lower_sub or "studiebolig" in lower_sub:
                prop_type = "student"
            elif lower_sub.startswith("hus") or lower_sub.startswith("villa") or lower_sub.startswith("rækkehus"):
                prop_type = "house"
            else:
                prop_type = "apartment"

            city_area = None
            area_split = re.split(r"\s+(?:i|på)\s+", sub_text, maxsplit=1)
            if len(area_split) == 2:
                city_area = area_split[1].strip()
            postal_code = extract_postcode(city_area or sub_text) or extract_postcode(title)

            seen.add(ext_id)
            listings.append(
                Listing(
                    source=cls.name,
                    external_id=ext_id,
                    title=title,
                    url=f"{_BASE_URL}{href}" if href.startswith("/") else href,
                    rent_dkk=rent_dkk,
                    aconto_dkk=None,
                    sqm=sqm,
                    rooms=rooms,
                    postal_code=postal_code,
                    city_area=city_area,
                    property_type=prop_type,
                    rental_period_months=rental_months,
                    is_unlimited=is_unlimited,
                )
            )

        return listings
