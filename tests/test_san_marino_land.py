import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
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

    def test_brunei_date_and_replacement(self):
        status = {"country": "bn", "environment": "prod", "binding": "a" * 64,
                  "code": "judgment-published", "decision_date": "2026-12-01", "pdf_sha256": "b" * 64}
        with TemporaryDirectory() as directory, patch("bell.HTTPConnection") as connection:
            db = Path(directory) / "watch.sqlite"
            response = connection.return_value.getresponse.return_value
            response.status = 200
            for day, digest, added in ((1, "b", 1), (1, "b", 0), (2, "b", 1), (2, "c", 1)):
                status.update(decision_date=f"2026-12-0{day}", pdf_sha256=digest * 64)
                response.read.return_value = json.dumps(status).encode()
                snapshot = provider_snapshot("bn", "appeal", "office", "prod", 8000)
                self.assertEqual(ingest(db, snapshot)[0], added)
            status["pdf_sha256"] = "invalid"
            response.read.return_value = json.dumps(status).encode()
            with self.assertRaises(ValueError):
                provider_snapshot("bn", "appeal", "office", "prod", 8000)
            self.assertEqual(len(read_archive(db, 10)["items"]), 3)
