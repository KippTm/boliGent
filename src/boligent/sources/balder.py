from __future__ import annotations

import re

import httpx
from bs4 import BeautifulSoup

from boligent.config import SearchConfig
from boligent.http import get_with_backoff
from boligent.models import Listing
from boligent.postcodes import extract_postcode
from boligent.sources.base import BaseSource

_BASE_URL = "https://www.balder.dk"
_LIST_URL = f"{_BASE_URL}/lejeboliger"

_SQM_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:kvm|m²|m2)", re.IGNORECASE)
_ROOMS_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*vær\.?", re.IGNORECASE)
_PRICE_RE = re.compile(r"(\d{1,3}(?:\.\d{3})+|\d{4,6})\s*kr\.?", re.IGNORECASE)


class BalderSource(BaseSource):
    name = "balder"
    display_name = "Balder (direct landlord)"
    home_url = _LIST_URL
    kind = "direct_landlord"

    def fetch(
        self,
        client: httpx.Client,
        search: SearchConfig,
        *,
        max_pages: int = 3,
    ) -> list[Listing]:
        del search, max_pages
        resp = get_with_backoff(client, _LIST_URL)
        return self.parse_html(resp.text)

    @classmethod
    def parse_html(cls, html: str) -> list[Listing]:
        soup = BeautifulSoup(html, "html.parser")
        seen: set[str] = set()
        listings: list[Listing] = []

        for anchor in soup.find_all("a", href=True):
            href = str(anchor["href"])
            if not href.startswith("/lejeboliger/") or href == "/lejeboliger/":
                continue
            slug = href.strip("/").split("/")[-1]
            if not slug or slug in seen:
                continue

            text = anchor.get_text(" ", strip=True)
            price_match = _PRICE_RE.search(text)
            if not price_match:
                continue
            rent_dkk = int(price_match.group(1).replace(".", ""))

            header = anchor.find("header")
            city_area = None
            address = None
            if header:
                p_tag = header.find("p")
                h3_tag = header.find("h3")
                if p_tag:
                    city_area = p_tag.get_text(" ", strip=True).replace(" ,", ",")
                if h3_tag:
                    address = h3_tag.get_text(" ", strip=True)

            postal_code = extract_postcode(f"{city_area or ''} {slug}")

            sqm_match = _SQM_RE.search(text)
            sqm = float(sqm_match.group(1).replace(",", ".")) if sqm_match else None

            rooms_match = _ROOMS_RE.search(text)
            rooms = float(rooms_match.group(1).replace(",", ".")) if rooms_match else None

            if city_area and "," in city_area:
                city_clean = city_area.split(",", 1)[0].strip()
            else:
                city_clean = city_area

            title = address or slug.replace("-", " ").title()
            if rooms:
                rooms_label = int(rooms) if rooms.is_integer() else rooms
                title = f"{rooms_label}-værelses lejlighed — {title}"

            seen.add(slug)
            listings.append(
                Listing(
                    source=cls.name,
                    external_id=slug,
                    title=title,
                    url=f"{_BASE_URL}{href}",
                    rent_dkk=rent_dkk,
                    aconto_dkk=None,
                    sqm=sqm,
                    rooms=rooms,
                    postal_code=postal_code,
                    city_area=city_clean,
                    address=address,
                    property_type="apartment",
                    rental_period_months=None,
                    is_unlimited=True,
                )
            )

        return listings
