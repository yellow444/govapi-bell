from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bell import ingest, read_archive
from public_case_watch import sequenced_event


class LuxembourgPetitionTests(unittest.TestCase):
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
