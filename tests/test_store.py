from pathlib import Path
import tempfile
import unittest

from boligent.models import Listing
from boligent.store import ListingStore


class TestStore(unittest.TestCase):
    def test_deduplication_and_price_drop(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "test.db"
            l1 = Listing(
                source="boligportal",
                external_id="101",
                title="2-værelses",
                url="https://example.com/101",
                rent_dkk=9000,
                aconto_dkk=800,
                sqm=55.0,
                postal_code=2200,
            )

            with ListingStore(db) as store:
                self.assertFalse(store.is_initialized())
                diffs1 = store.upsert_and_diff([l1])
                store.mark_initialized()
                self.assertEqual(len(diffs1), 1)
                self.assertEqual(diffs1[0].kind, "new")
                self.assertTrue(store.is_initialized())

                # Second pass with identical price -> no diff
                diffs2 = store.upsert_and_diff([l1])
                self.assertEqual(diffs2, [])

                # Third pass with lower price -> price_drop diff
                l1_cheaper = Listing(
                    source="boligportal",
                    external_id="101",
                    title="2-værelses",
                    url="https://example.com/101",
                    rent_dkk=8500,
                    aconto_dkk=800,
                    sqm=55.0,
                    postal_code=2200,
                )
                diffs3 = store.upsert_and_diff([l1_cheaper])
                self.assertEqual(len(diffs3), 1)
                self.assertEqual(diffs3[0].kind, "price_drop")
                self.assertEqual(diffs3[0].previous_price_dkk, 9800)

                stats = store.stats()
                self.assertEqual(stats["total_seen"], 1)
                self.assertEqual(stats["by_source"], {"boligportal": 1})


if __name__ == "__main__":
    unittest.main()
