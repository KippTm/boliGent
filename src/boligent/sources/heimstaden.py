from __future__ import annotations

import json
import re

import httpx

from boligent.config import SearchConfig
from boligent.http import get_with_backoff
from boligent.models import Listing
from boligent.postcodes import extract_postcode
from boligent.sources.base import BaseSource

_BASE_URL = "https://www.heimstaden.dk"
_FEED_URL = f"{_BASE_URL}/ledige-lejeboliger/"
_RENTALS_RE = re.compile(r"var\s+_rentals\s*=\s*(\[.*?\]);", re.DOTALL)


def _parse_yes_no(value: str | None) -> bool | None:
    if not value:
        return None
    lower = value.strip().lower()
    if lower.startswith("ja"):
        return True
    if lower.startswith("nej"):
        return False
    return None


class HeimstadenSource(BaseSource):
    name = "heimstaden"
    display_name = "Heimstaden (direct landlord)"
    home_url = _FEED_URL
    kind = "direct_landlord"

    def fetch(
        self,
        client: httpx.Client,
        search: SearchConfig,
        *,
        max_pages: int = 3,
    ) -> list[Listing]:
        del search, max_pages  # Single embedded JSON array covers all Denmark listings
        resp = get_with_backoff(client, _FEED_URL)
        return self.parse_html(resp.text)

    @classmethod
    def parse_html(cls, html: str) -> list[Listing]:
        match = _RENTALS_RE.search(html)
        if not match:
            return []
        raw_items = json.loads(match.group(1))
        listings: list[Listing] = []
        for row in raw_items:
            listing = cls._parse_item(row)
            if listing is not None:
                listings.append(listing)
        return listings

    @classmethod
    def _parse_item(cls, row: dict) -> Listing | None:
        sags_nr = row.get("SagsNr")
        leje = row.get("Leje")
        slug = row.get("slug")
        if sags_nr is None or leje is None or not slug:
            return None

        bolig_type = str(row.get("BoligType") or "").lower()
        if "værelse" in bolig_type:
            prop_type = "room"
        elif "ungdom" in bolig_type or "studie" in bolig_type:
            prop_type = "student"
        elif "hus" in bolig_type or "rækkehus" in bolig_type or "villa" in bolig_type:
            prop_type = "house"
        else:
            prop_type = "apartment"

        post_raw = str(row.get("PostNr") or "").strip()
        postal_code = int(post_raw) if post_raw.isdigit() else extract_postcode(row.get("ByNavn"))

        sqm = None
        if row.get("Areal") not in (None, ""):
            try:
                sqm = float(str(row["Areal"]).replace(",", "."))
            except ValueError:
                sqm = None

        rooms = None
        if row.get("Rum") not in (None, ""):
            try:
                rooms = float(row["Rum"])
            except (TypeError, ValueError):
                rooms = None

        elevator = None
        balcony = None
        pets_allowed = None
        for fac in row.get("Faciliteter") or []:
            if not isinstance(fac, dict):
                continue
            fname = str(fac.get("name") or "").lower()
            fval = str(fac.get("value") or "")
            if "elevator" in fname:
                elevator = _parse_yes_no(fval)
            elif "altan" in fname or "terrasse" in fname:
                balcony = _parse_yes_no(fval)
            elif "husdyr" in fname or "kæledyr" in fname:
                pets_allowed = _parse_yes_no(fval)

        address = str(row.get("Adresse1") or "").strip() or None
        city = str(row.get("ByNavn") or "").strip() or None
        rooms_str = f"{int(rooms)}-værelses " if rooms and rooms.is_integer() else ""
        title = f"{rooms_str}{row.get('BoligType') or 'Lejlighed'} — {address or city or sags_nr}"

        image_url = None
        img = row.get("image")
        if isinstance(img, dict):
            image_url = (img.get("urls") or {}).get("raw")

        clean_slug = str(slug).strip("/")
        url = f"{_BASE_URL}/lejebolig/{clean_slug}/"

        return Listing(
            source=cls.name,
            external_id=str(sags_nr),
            title=title.strip(),
            url=url,
            rent_dkk=int(round(float(leje))),
            aconto_dkk=None,
            sqm=sqm,
            rooms=rooms,
            postal_code=postal_code,
            city_area=city,
            address=address,
            property_type=prop_type,
            rental_period_months=None,
            is_unlimited=True,
            available_from=row.get("LedigPrDato") or row.get("availableDate"),
            pets_allowed=pets_allowed,
            balcony=balcony,
            elevator=elevator,
            image_url=image_url,
        )
