from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bell import ingest, read_archive
from public_case_watch import dated_event


class JamaicaAwardTests(unittest.TestCase):
    def test_changes_and_reversion(self):
        item = {"received_at": "2026-12-27T00:00:00+00:00",
                "subject": "award · Contract award notice published"}
        snapshot = {"schema": 1, "country": "jm", "environment": "prod", "organization": "office",
                    "case_binding": ("award", "a" * 64), "items": [item]}
        first, corrected = "2026-12-23", "2026-12-24"
        with TemporaryDirectory() as directory:
            db = Path(directory) / "watch.sqlite"
            for date, expected in ((first, 1), (first, 0), (corrected, 1), (first, 1)):
                item["id"] = f"gojep:award:1.contract-award-notice-published.{date}"
                self.assertEqual(ingest(db, snapshot)[0], expected)
            snapshot["case_binding"] = ("award", "b" * 64)
            with self.assertRaises(ValueError):
                ingest(db, snapshot)
            events = [dated_event("jm", row["id"].split(":")[-1]) for row in read_archive(db, 10)["items"]]
            events.sort(key=lambda event: event["sequence"])
            self.assertEqual([event["decision_date"] for event in events], [first, corrected, first])
            self.assertEqual([event["sequence"] for event in events], [1, 2, 3])

    def test_invalid_award(self):
        for value in ("1.approved.2026-12-23", "1.contract-award-notice-published.2026-02-29",
                      "1.contract-award-notice-published.none"):
            with self.assertRaises(ValueError):
                dated_event("jm", value)
