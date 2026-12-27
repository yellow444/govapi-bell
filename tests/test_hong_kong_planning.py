from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bell import ingest, read_archive
from public_case_watch import hk_event


class PlanningDecisionTests(unittest.TestCase):
    def test_changes_and_reversion(self):
        item = {"received_at": "2026-12-27T00:00:00+00:00"}
        snapshot = {"schema": 1, "country": "hk", "environment": "prod", "organization": "office",
                    "case_binding": ("planning", "a" * 64), "items": [item]}
        first = "approved-agreed.2026-05-08"
        corrected = "approved-agreed.2026-05-09"
        changed = "deferred.2026-05-09"
        with TemporaryDirectory() as directory:
            db = Path(directory) / "watch.sqlite"
            for value, expected in ((first, 1), (first, 0), (corrected, 1), (changed, 1), (first, 1)):
                item["id"] = "tpb:planning:1." + value
                item["subject"] = "planning · " + hk_event("1." + value)["status"]
                self.assertEqual(ingest(db, snapshot)[0], expected)
            snapshot["case_binding"] = ("planning", "b" * 64)
            with self.assertRaises(ValueError):
                ingest(db, snapshot)
            items = read_archive(db, 10)["items"]
            events = sorted((hk_event(row["id"].split(":")[-1]) for row in items), key=lambda e: e["sequence"])
            self.assertEqual(events, [hk_event(f"{i}.{value}") for i, value in
                                      enumerate((first, corrected, changed, first), 1)])

    def test_invalid_events(self):
        for value in ("0.deferred.2026-05-08", "1.unknown.2026-05-08", "1.deferred.2026-02-29", "1.deferred.none"):
            with self.assertRaises(ValueError):
                hk_event(value)
