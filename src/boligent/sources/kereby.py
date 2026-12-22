from __future__ import annotations

import httpx
from bs4 import BeautifulSoup

from boligent.config import SearchConfig
from boligent.http import get_with_backoff
from boligent.models import Listing
from boligent.postcodes import extract_postcode
from boligent.sources.base import BaseSource

_LIST_URL = "https://kereby.dk/bolig/"


class KerebySource(BaseSource):
    name = "kereby"
    display_name = "Kereby (direct landlord)"
    home_url = _LIST_URL
    kind = "direct_landlord"

    def fetch(
        self,
        client: httpx.Client,
        search: SearchConfig,
        *,
        max_pages: int = 3,
    ) -> list[Listing]:
        del search, max_pages  # All current listings render on the single catalog page
        resp = get_with_backoff(client, _LIST_URL)
        return self.parse_html(resp.text)

    @classmethod
    def parse_html(cls, html: str) -> list[Listing]:
        soup = BeautifulSoup(html, "html.parser")
        listings: list[Listing] = []
        seen: set[str] = set()

        for card in soup.select("article.jorato-case-card"):
            # Only include currently available listings (skip 'reserved' and 'completed')
            state = str(card.get("data-state") or "").strip().lower()
            if state != "available":
                continue

            link = card.find("a", href=True)
            if not link:
                continue
            url = str(link["href"]).strip()
            if not url:
                continue

            card_id = str(card.get("data-card-id") or "").strip() or url.rstrip("/").split("/")[-1]
            if not card_id or card_id in seen:
                continue

            rent_raw = str(card.get("data-rent") or "").strip()
            if not rent_raw:
                continue
            try:
                rent_dkk = int(round(float(rent_raw)))
            except ValueError:
                continue

            sqm = None
            size_raw = str(card.get("data-size") or "").strip()
            if size_raw:
                try:
                    sqm = float(size_raw.replace(",", "."))
                except ValueError:
                    sqm = None

            rooms = None
            rooms_raw = str(card.get("data-rooms") or "").strip()
            if rooms_raw:
                try:
                    rooms = float(rooms_raw.replace(",", "."))
                except ValueError:
                    rooms = None

            loc_el = card.select_one(".jorato-case-card__location-text")
            location_text = loc_el.get_text(" ", strip=True) if loc_el else ""

            zip_raw = str(card.get("data-zip") or "").strip()
            postal_code = int(zip_raw) if zip_raw.isdigit() else extract_postcode(location_text)

            address = None
            city_area = None
            if location_text:
                parts = [p.strip() for p in location_text.rsplit(",", 1)]
                if len(parts) == 2:
                    address = parts[0]
                    # Strip leading 4-digit postal code from city portion if present
                    city_tokens = parts[1].split(None, 1)
                    city_area = city_tokens[1] if len(city_tokens) == 2 and city_tokens[0].isdigit() else parts[1]
                else:
                    address = location_text

            headline_el = card.select_one(".jorato-case-card__headline")
            title = (
                headline_el.get_text(" ", strip=True)
                if headline_el
                else address or f"Kereby #{card_id}"
            )

            req_tags = {
                tag.strip().lower()
                for tag in str(card.get("data-req") or "").split("|")
                if tag.strip()
            }
            balcony = True if any("altan" in t or "terrasse" in t for t in req_tags) else None
            elevator = True if "elevator" in req_tags else None
            pets_allowed = True if any("husdyr" in t or "kæledyr" in t for t in req_tags) else None

            img_el = card.select_one("img.jorato-case-card__slide-img")
            image_url = str(img_el.get("src")).strip() if img_el and img_el.get("src") else None

            seen.add(card_id)
            listings.append(
                Listing(
                    source=cls.name,
                    external_id=card_id,
                    title=title,
                    url=url,
                    rent_dkk=rent_dkk,
                    aconto_dkk=None,
                    sqm=sqm,
                    rooms=rooms,
                    postal_code=postal_code,
                    city_area=city_area,
                    address=address,
                    property_type="apartment",
                    rental_period_months=None,
                    is_unlimited=True,
                    pets_allowed=pets_allowed,
                    balcony=balcony,
                    elevator=elevator,
                    image_url=image_url,
                )
            )

        return listings
