import json
import unittest

import httpx

from boligent.config import SearchConfig
from boligent.sources.balder import BalderSource
from boligent.sources.boligportal import BoligPortalSource
from boligent.sources.edc import EdcSource
from boligent.sources.heimstaden import HeimstadenSource
from boligent.sources.kereby import KerebySource
from boligent.sources.lejebolig import LejeboligSource


class TestSourceParsers(unittest.TestCase):
    def test_boligportal_parser(self) -> None:
        payload = {
            "props": {
                "page_props": {
                    "result_count": 1,
                    "results": [
                        {
                            "id": 5700931,
                            "url": "/lejligheder/k%C3%B8benhavn/62m2-2-vaer-id-5700931",
                            "category": "rental_apartment",
                            "city": "København",
                            "city_area": "København Ø",
                            "street_name": "Willemoesgade",
                            "street_number": "12",
                            "postal_code": "2100",
                            "title": "2 værelses lejlighed på Willemoesgade",
                            "rooms": 2.0,
                            "size_m2": 62.0,
                            "monthly_rent": 8900.0,
                            "monthly_rent_extra_costs": 700.0,
                            "rental_period": 0,
                            "available_from": "2027-01-01",
                            "features": {"pet_friendly": True, "balcony": False, "elevator": None, "student_only": False},
                        }
                    ],
                }
            }
        }
        html = f'<html><script id="store" type="application/json">{json.dumps(payload)}</script></html>'
        items, count = BoligPortalSource.parse_html(html)
        self.assertEqual(count, 1)
        self.assertEqual(len(items), 1)
        item = items[0]
        self.assertEqual(item.external_id, "5700931")
        self.assertEqual(item.rent_dkk, 8900)
        self.assertEqual(item.aconto_dkk, 700)
        self.assertEqual(item.total_monthly_dkk, 9600)
        self.assertEqual(item.postal_code, 2100)
        self.assertTrue(item.is_unlimited)
        self.assertTrue(item.pets_allowed)

    def test_heimstaden_parser(self) -> None:
        rentals = [
            {
                "SagsNr": 47770,
                "BoligType": "Lejlighed",
                "Areal": "54.0",
                "Leje": 9300,
                "Adresse1": "C.F. Richs Vej 105C, 3. 307",
                "Rum": 2,
                "PostNr": "2000",
                "ByNavn": "Frederiksberg",
                "LedigPrDato": "07-01-2027",
                "slug": "cf-richs-vej-105c-2000-frederiksberg",
                "Faciliteter": [
                    {"name": "Elevator", "value": "Ja"},
                    {"name": "Altan/terrasse", "value": "Nej"},
                ],
            }
        ]
        html = f"<script>var _rentals = {json.dumps(rentals)};</script>"
        items = HeimstadenSource.parse_html(html)
        self.assertEqual(len(items), 1)
        item = items[0]
        self.assertEqual(item.external_id, "47770")
        self.assertEqual(item.postal_code, 2000)
        self.assertEqual(item.sqm, 54.0)
        self.assertEqual(item.rent_dkk, 9300)
        self.assertTrue(item.elevator)
        self.assertFalse(item.balcony)
        self.assertEqual(item.url, "https://www.heimstaden.dk/lejebolig/cf-richs-vej-105c-2000-frederiksberg/")

    def test_balder_parser(self) -> None:
        html = """
        <a href="/lejeboliger/oeresundsvej-159-4-mf-2300-koebenhavn-s-danmark">
          <header>
            <p>København S, 2300</p>
            <h3>Øresundsvej 159, 4. mf.</h3>
          </header>
          <div>58 kvm · 2 vær.</div>
          <footer>
            <p>Leje ekskl. a conto pr. md.</p>
            <p>9.800 kr.</p>
          </footer>
        </a>
        """
        items = BalderSource.parse_html(html)
        self.assertEqual(len(items), 1)
        item = items[0]
        self.assertEqual(item.postal_code, 2300)
        self.assertEqual(item.rent_dkk, 9800)
        self.assertEqual(item.sqm, 58.0)
        self.assertEqual(item.rooms, 2.0)

    def test_edc_parser(self) -> None:
        payload = {
            "initialCases": {
                "totalPages": 2,
                "items": [
                    {
                        "id": 2514554,
                        "address": "Ørestads Boulevard 126 B",
                        "zipCode": "2300",
                        "city": "København S",
                        "estateTypeName": "Lejlighed",
                        "urlPath": "/leje/lejlighed/2300-koebenhavn-s/11810430/",
                        "rooms": {"value": 2},
                        "livingArea": {"value": 56},
                        "rent": {"value": 9500},
                        "isRented": False,
                        "isSold": False,
                    }
                ],
            }
        }
        html = f'<script type="application/json">{json.dumps(payload)}</script>'
        items, total_pages = EdcSource.parse_html(html)
        self.assertEqual(total_pages, 2)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].postal_code, 2300)
        self.assertEqual(items[0].sqm, 56.0)
        self.assertEqual(items[0].rent_dkk, 9500)

    def test_lejebolig_parser_skips_dummy_cards(self) -> None:
        html = """
        <div aria-hidden="true" class="lease-item-inner group">
          <a data-source="SearchLeaseDummy">
            <div class="lease-description"><h2>Dummy bait listing</h2></div>
            <div class="rent">6.500,-</div>
          </a>
        </div>
        <div class="lease-item-inner group">
          <a href="/lejebolig/1924079/dejlig-lejlighed">
            <div class="lease-description"><h2>Dejlig 2-værelses i Sydhavnen</h2></div>
            <div class="lease-sub-header"><div>Lejlighed på Nørrebro</div></div>
            <div class="lease-specs">
              <div class="rent">9.400,-</div>
              <div class="lease-spec"><img src="/resultat-stat-areal.png"/><span>55</span></div>
              <div class="lease-spec"><img src="/resultat-stat-vaerelser.png"/><span>2</span></div>
              <div class="lease-spec"><img src="/resultat-stat-periode.png"/><span>Ubegrænset</span></div>
            </div>
          </a>
        </div>
        """
        items = LejeboligSource.parse_html(html)
        self.assertEqual(len(items), 1)
        item = items[0]
        self.assertEqual(item.external_id, "1924079")
        self.assertEqual(item.rent_dkk, 9400)
        self.assertEqual(item.sqm, 55.0)
        self.assertEqual(item.rooms, 2.0)
        self.assertEqual(item.city_area, "Nørrebro")
        self.assertEqual(item.postal_code, 2200)
        self.assertTrue(item.is_unlimited)

    def test_kereby_parser_only_includes_available(self) -> None:
        html = """
        <article class="jorato-case-card" data-card-id="28943" data-rent="10117" data-rooms="2" data-size="64" data-state="reserved" data-zip="2300">
          <div class="jorato-case-card__link">
            <span class="jorato-case-card__location-text">Rodosvej 3, 1. th, 2300 København S</span>
          </div>
        </article>
        <article class="jorato-case-card" data-card-id="28805" data-rent="11500" data-req="Altan|Elevator" data-rooms="2" data-size="68" data-state="available" data-zip="2200">
          <a class="jorato-case-card__link" href="https://kereby.dk/bolig/norrebrogade-10-2200-kobenhavn-n/">
            <img class="jorato-case-card__slide-img" src="https://media.jorato.com/main.webp" />
            <span class="jorato-case-card__location-text">Nørrebrogade 10, 2. tv, 2200 København N</span>
            <p class="jorato-case-card__headline">Lys 2-værelses lejlighed på Nørrebro</p>
          </a>
        </article>
        """
        items = KerebySource.parse_html(html)
        self.assertEqual(len(items), 1)
        item = items[0]
        self.assertEqual(item.external_id, "28805")
        self.assertEqual(item.rent_dkk, 11500)
        self.assertEqual(item.sqm, 68.0)
        self.assertEqual(item.rooms, 2.0)
        self.assertEqual(item.postal_code, 2200)
        self.assertEqual(item.city_area, "København N")
        self.assertEqual(item.address, "Nørrebrogade 10, 2. tv")
        self.assertTrue(item.balcony)
        self.assertTrue(item.elevator)
        self.assertTrue(item.is_unlimited)

    def test_edc_fetch_uses_apartment_section_when_excluding_rooms(self) -> None:
        requested_urls: list[str] = []

        def handler(request: httpx.Request) -> httpx.Response:
            requested_urls.append(str(request.url))
            payload = {"initialCases": {"totalPages": 1, "items": []}}
            html = f'<script type="application/json">{json.dumps(payload)}</script>'
            return httpx.Response(200, text=html, request=request)

        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            EdcSource().fetch(client, SearchConfig(exclude_rooms=True), max_pages=1)

        self.assertTrue(all("/lejebolig/lejlighed/" in url for url in requested_urls))

        requested_urls.clear()
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            EdcSource().fetch(client, SearchConfig(exclude_rooms=False), max_pages=1)

        self.assertTrue(all("/lejebolig/lejlighed/" not in url for url in requested_urls))

    def test_boligportal_fetch_skips_redundant_frederiksberg_query(self) -> None:
        requested_urls: list[str] = []

        def handler(request: httpx.Request) -> httpx.Response:
            requested_urls.append(str(request.url))
            payload = {"props": {"page_props": {"result_count": 0, "results": []}}}
            html = f'<html><script id="store">{json.dumps(payload)}</script></html>'
            return httpx.Response(200, text=html, request=request)

        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            BoligPortalSource().fetch(client, SearchConfig(), max_pages=2)

        self.assertEqual(len(requested_urls), 1)
        self.assertIn("/lejligheder/k%C3%B8benhavn/", requested_urls[0])
        self.assertFalse(any("frederiksberg" in url for url in requested_urls))


if __name__ == "__main__":
    unittest.main()
