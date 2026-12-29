import unittest

from boligent.config import SearchConfig
from boligent.filters import matches_search
from boligent.models import Listing


def _make_listing(**overrides) -> Listing:
    defaults = dict(
        source="boligportal",
        external_id="1",
        title="2-værelses lejlighed på Nørrebro",
        url="https://example.com/1",
        rent_dkk=8800,
        aconto_dkk=900,
        sqm=58.0,
        rooms=2.0,
        postal_code=2200,
        city_area="København N",
        property_type="apartment",
        rental_period_months=None,
        is_unlimited=True,
    )
    defaults.update(overrides)
    return Listing(**defaults)


class TestFilters(unittest.TestCase):
    def test_matching_apartment_passes(self) -> None:
        cfg = SearchConfig()
        ok, reason = matches_search(_make_listing(), cfg)
        self.assertTrue(ok, reason)

    def test_total_rent_plus_aconto_enforced(self) -> None:
        cfg = SearchConfig(max_price_dkk=10000)
        # 9400 + 800 aconto = 10200 > 10000 -> rejected
        ok, reason = matches_search(_make_listing(rent_dkk=9400, aconto_dkk=800), cfg)
        self.assertFalse(ok)
        self.assertIn("10200", reason or "")

        # 9200 + 800 aconto = 10000 -> accepted
        ok, _ = matches_search(_make_listing(rent_dkk=9200, aconto_dkk=800), cfg)
        self.assertTrue(ok)

    def test_assumed_aconto_when_missing(self) -> None:
        listing = _make_listing(rent_dkk=9500, aconto_dkk=None)
        self.assertTrue(matches_search(listing, SearchConfig(max_price_dkk=10000, assumed_aconto_when_missing_dkk=0))[0])
        self.assertFalse(matches_search(listing, SearchConfig(max_price_dkk=10000, assumed_aconto_when_missing_dkk=800))[0])

    def test_postcodes_include_frederiksberg_exclude_bronshoj_and_vanlose(self) -> None:
        cfg = SearchConfig()
        self.assertTrue(matches_search(_make_listing(postal_code=2000), cfg)[0])
        self.assertTrue(matches_search(_make_listing(postal_code=1850), cfg)[0])
        self.assertFalse(matches_search(_make_listing(postal_code=2700), cfg)[0])
        self.assertFalse(matches_search(_make_listing(postal_code=2720), cfg)[0])

    def test_size_and_exclusions(self) -> None:
        cfg = SearchConfig()
        # Too small
        self.assertFalse(matches_search(_make_listing(sqm=49.5), cfg)[0])
        # Room excluded, but "2-værelses lejlighed" NOT excluded
        self.assertTrue(matches_search(_make_listing(title="2-værelses lejlighed"), cfg)[0])
        self.assertFalse(matches_search(_make_listing(title="Lyst værelse på Nørrebro"), cfg)[0])
        self.assertFalse(matches_search(_make_listing(property_type="room"), cfg)[0])
        self.assertFalse(matches_search(_make_listing(property_type="student"), cfg)[0])
        # Short sublet excluded (<12m), 12m accepted
        self.assertFalse(matches_search(_make_listing(rental_period_months=6, is_unlimited=False), cfg)[0])
        self.assertTrue(matches_search(_make_listing(rental_period_months=12, is_unlimited=False), cfg)[0])

    def test_amenities_best_effort_vs_strict(self) -> None:
        listing = _make_listing(pets_allowed=None)
        self.assertTrue(matches_search(listing, SearchConfig(pets_allowed=True, strict_amenities=False))[0])
        self.assertFalse(matches_search(listing, SearchConfig(pets_allowed=True, strict_amenities=True))[0])
        self.assertFalse(matches_search(_make_listing(pets_allowed=False), SearchConfig(pets_allowed=True))[0])

    def test_english_room_exclusions_without_false_positives(self) -> None:
        cfg = SearchConfig(exclude_rooms=True)
        for room_title in (
            "Room Available in Vestamager Rækkehus – Available from 18th January",
            "Bright furnished room in Nørrebro",
            "Room for rent in Frederiksberg",
            "Private room in Valby",
            "1 room in shared apartment",
            "Roommate wanted in Amager",
            "Deleværelse på Amager",
        ):
            ok, _ = matches_search(_make_listing(title=room_title), cfg)
            self.assertFalse(ok, f"Expected room listing to be excluded: {room_title!r}")

        for apt_title in (
            "1 BEDROOM APARTMENT CLOSE TO CBS AND METRO STATION",
            "2 room apartment in Nørrebro",
            "Bright apartment with large living room in Valby",
        ):
            ok, reason = matches_search(_make_listing(title=apt_title), cfg)
            self.assertTrue(ok, f"Expected apartment listing to pass ({reason}): {apt_title!r}")

        # English rooms are allowed when exclude_rooms=False
        allow_rooms_cfg = SearchConfig(exclude_rooms=False)
        self.assertTrue(
            matches_search(_make_listing(title="Room Available in Vestamager Rækkehus"), allow_rooms_cfg)[0]
        )


if __name__ == "__main__":
    unittest.main()
