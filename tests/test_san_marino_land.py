from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bell import ingest, read_archive
from public_case_watch import dated_event


class UpteTests(unittest.TestCase):
    def test_date_and_file_changes(self):
        item = {"received_at": "2026-12-27T00:00:00+00:00",
                "subject": "resolution · State Congress resolution listed in land-acquisition register"}
        snapshot = {"schema": 1, "country": "sm", "environment": "prod", "organization": "office",
                    "case_binding": ("resolution", "a" * 64), "items": [item]}
        first = "2025-07-09." + "a" * 64
        changed_date = "2025-07-10." + "a" * 64
        changed_pdf = "2025-07-10." + "b" * 64
        with TemporaryDirectory() as directory:
            db = Path(directory) / "watch.sqlite"
            for value, expected in ((first, 1), (first, 0), (changed_date, 1), (changed_pdf, 1), (first, 1)):
                item["id"] = "upte:resolution:1." + value
                self.assertEqual(ingest(db, snapshot)[0], expected)
            snapshot["case_binding"] = ("resolution", "b" * 64)
            with self.assertRaises(ValueError):
                ingest(db, snapshot)
            events = [dated_event("sm", row["id"].split(":")[-1]) for row in read_archive(db, 10)["items"]]
            events.sort(key=lambda event: event["sequence"])
            self.assertEqual(events, [dated_event("sm", f"{i}.{value}") for i, value in
                                      enumerate((first, changed_date, changed_pdf, first), 1)])

    def test_invalid_date_and_hash(self):
        for value in ("1.2025-02-29." + "a" * 64, "1.2025-07-09." + "a" * 63, "1.2025-07-09." + "g" * 64):
            with self.assertRaises(ValueError):
                dated_event("sm", value)
