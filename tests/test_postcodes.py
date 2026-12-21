import unittest

from boligent.postcodes import (
    DEFAULT_COPENHAGEN_POSTCODE_SPECS,
    extract_postcode,
    infer_postcode_from_district,
    parse_postcode_specs,
)


class TestPostcodes(unittest.TestCase):
    def test_default_copenhagen_includes_core_and_frederiksberg_excludes_outer(self) -> None:
        codes = parse_postcode_specs(DEFAULT_COPENHAGEN_POSTCODE_SPECS)
        # Included: Indre By, Vesterbro, Frederiksberg C & 2000, Østerbro, Nordhavn, Nørrebro, Amager, NV, SV, Valby
        for expected_in in (1000, 1450, 1650, 1800, 1950, 2000, 2100, 2150, 2200, 2300, 2400, 2450, 2500):
            self.assertIn(expected_in, codes)
        # Excluded: Brønshøj, Vanløse, Greater Copenhagen suburbs
        for expected_out in (2600, 2650, 2700, 2720, 2770, 2800, 2820, 2860, 2900):
            self.assertNotIn(expected_out, codes)

    def test_invalid_range_raises(self) -> None:
        with self.assertRaises(ValueError):
            parse_postcode_specs(["2500-2100"])
        with self.assertRaises(ValueError):
            parse_postcode_specs(["abc"])

    def test_extract_postcode_numeric_and_district(self) -> None:
        self.assertEqual(extract_postcode("Tagensvej 10, 2200 København N"), 2200)
        self.assertEqual(extract_postcode("Lejlighed i Sydhavnen"), 2450)
        self.assertEqual(extract_postcode("Lejlighed i Brønshøj"), 2700)
        self.assertEqual(extract_postcode("Lejlighed i Gentofte"), 2820)
        self.assertEqual(infer_postcode_from_district("Frederiksberg C"), 1800)
        self.assertEqual(infer_postcode_from_district("Frederiksberg"), 2000)


if __name__ == "__main__":
    unittest.main()
