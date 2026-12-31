from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bell import ingest, read_archive
from public_case_watch import petition_observation, sequenced_event


class LuxembourgPetitionTests(unittest.TestCase):
    def test_details_after_stage_only_history(self):
        item = {"received_at": "2026-12-30T00:00:00+00:00", "subject": "record · Collecting signatures",
                "id": "petition:record:1.collecting-signatures"}
        snapshot = {"schema": 1, "country": "lu", "environment": "prod", "organization": "office",
                    "case_binding": ("record", "a" * 64), "items": [item]}
        details = {"filing_date": "2026-11-08", "collection_start": "2026-11-26",
                   "electronic_signatures": 1323, "valid_signatures": None, "threshold": 5500}
        with TemporaryDirectory() as directory:
            db = Path(directory) / "watch.sqlite"
            self.assertEqual(ingest(db, snapshot)[0], 1)
            for change in ({}, {"electronic_signatures": 1322}, {"electronic_signatures": 0},
                           {"valid_signatures": 10}, {"threshold": 4500}, {"filing_date": "2026-11-07"},
                           {"collection_start": "2026-11-27"}, {}):
                value = petition_observation("collecting-signatures", {**details, **change})
                item["id"] = "petition:record:1." + value
                self.assertEqual(ingest(db, snapshot)[0], 1)
                self.assertEqual(ingest(db, snapshot)[0], 0)
            self.assertEqual(len(read_archive(db, 10)["items"]), 9)
        for change in ({"electronic_signatures": -1}, {"threshold": 0}, {"valid_signatures": False},
                       {"filing_date": "2026-02-30"}, {"collection_start": "2026-11-01"}):
            with self.assertRaises(ValueError):
                petition_observation("collecting-signatures", {**details, **change})

    def test_stage_changes_and_reversion(self):
        item = {"received_at": "2026-12-30T00:00:00+00:00"}
        snapshot = {"schema": 1, "country": "lu", "environment": "prod", "organization": "office",
                    "case_binding": ("record", "a" * 64), "items": [item]}
        with TemporaryDirectory() as directory:
            db = Path(directory) / "watch.sqlite"
            for code in ("collecting-signatures", "threshold-not-reached", "collecting-signatures"):
                item["id"] = f"petition:record:1.{code}"
                item["subject"] = "record · " + sequenced_event("lu", "1." + code)["status"]
                self.assertEqual(ingest(db, snapshot)[0], 1)
                self.assertEqual(ingest(db, snapshot)[0], 0)
            self.assertEqual(len(read_archive(db, 10)["items"]), 3)
            snapshot["case_binding"] = ("record", "b" * 64)
            with self.assertRaises(ValueError):
                ingest(db, snapshot)
        with self.assertRaises(ValueError):
            sequenced_event("lu", "1.unknown")
