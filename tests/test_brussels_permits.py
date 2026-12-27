from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bell import ingest, read_archive
from public_case_watch import be_event


class BrusselsPermitTests(unittest.TestCase):
    def test_changes_and_reversion(self):
        item = {"received_at": "2026-12-27T00:00:00+00:00"}
        snapshot = {"schema": 1, "country": "be", "environment": "prod", "organization": "office",
                    "case_binding": ("permit", "a" * 64), "items": [item]}
        with TemporaryDirectory() as directory:
            db = Path(directory) / "watch.sqlite"
            for value, expected in (("instruction.none", 1), ("instruction.none", 0),
                                    ("octroy.2026-10-05", 1), ("octroy.2026-10-06", 1),
                                    ("recours.2026-10-06", 1), ("octroy.2026-10-06", 1),
                                    ("octroy.none", 1)):
                item["id"] = "openpermits:permit:1." + value
                item["subject"] = "permit · " + be_event("1." + value)["status"]
                self.assertEqual(ingest(db, snapshot)[0], expected)
            snapshot["case_binding"] = ("permit", "b" * 64)
            with self.assertRaises(ValueError):
                ingest(db, snapshot)
            items = read_archive(db, 10)["items"]
            events = sorted((be_event(row["id"].split(":")[-1]) for row in items), key=lambda e: e["sequence"])
            self.assertEqual([e["sequence"] for e in events], list(range(1, 7)))
            self.assertEqual([e["notification_date"] for e in events],
                             [None, "2026-10-05", "2026-10-06", "2026-10-06", "2026-10-06", None])

    def test_invalid_events(self):
        for value in ("0.recours.none", "1.unknown.none", "1.recours.2026-02-29", "1.recours."):
            with self.assertRaises(ValueError):
                be_event(value)
