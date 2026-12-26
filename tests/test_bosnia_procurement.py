from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bell import ingest, read_archive
from public_case_watch import BA_STATES, ba_event


class BosniaProcurementTests(unittest.TestCase):
    def test_changes_and_reversions(self):
        for kind in BA_STATES:
            details = "47866.2053311.246" if kind == "contract" else "1-2-3-4/26.123"
            original = f"{kind}.27.20261222T2300000000000Z.20261225T1433048642124Z.{details}"
            changed = original.replace("8642124Z", "8642125Z")
            revised = changed.replace(details, "47866.2053311.247" if kind == "contract" else "1-2-3-4/26.124")
            item = {"received_at": "2026-12-26T00:00:00+00:00", "subject": "record · " + BA_STATES[kind]}
            snapshot = {"schema": 1, "country": "ba", "environment": "prod", "organization": "office",
                        "case_binding": ("record", "a" * 64), "items": [item]}
            with self.subTest(kind=kind), TemporaryDirectory() as directory:
                db = Path(directory) / "watch.sqlite"
                for value, expected in ((original, 1), (original, 0), (changed, 1), (revised, 1), (original, 1)):
                    item["id"] = f"ejn:record:1.{value}"
                    self.assertEqual(ingest(db, snapshot)[0], expected)
                for bad in (original.replace(".27.", ".28."), original.replace("8642124Z", "864212Z")):
                    item["id"] = f"ejn:record:1.{bad}"
                    with self.assertRaises(ValueError):
                        ingest(db, snapshot)
                feed = read_archive(db, 10)
                self.assertEqual(feed["case_binding"], ["record", "a" * 64])
                self.assertEqual(sorted(ba_event(row["id"].split(":")[-1])["sequence"]
                                        for row in feed["items"]), [1, 2, 3, 4])
