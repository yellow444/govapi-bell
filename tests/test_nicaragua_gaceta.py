from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bell import ingest, read_archive
from public_case_watch import NI_STATES, ni_event, ni_publication


class PublicationTests(unittest.TestCase):
    def test_edition_changes_after_legacy_entry(self):
        item = {"subject": f"notice · {NI_STATES['Publicado']}", "received_at": "2040-03-05T00:00:00+00:00",
                "id": "la-gaceta:notice:1.Publicado.12.2040-03-04.-"}
        snapshot = {"schema": 1, "country": "ni", "environment": "prod", "organization": "office",
                    "case_binding": ("notice", "a" * 64), "items": [item]}
        baseline = ("2040-03-01", "Trámite A.1", "12", "2040-03-04")
        with TemporaryDirectory() as directory:
            db = Path(directory) / "watch.sqlite"
            self.assertEqual(ingest(db, snapshot)[0], 1)
            for fields in (baseline, ("2040-03-02", *baseline[1:]), (baseline[0], "B", *baseline[2:]),
                           (*baseline[:2], "13", baseline[3]), (*baseline[:3], "2040-03-05"), baseline):
                value = ni_publication("Publicado", "12", "2040-03-04", "-", *fields)
                item["id"] = "la-gaceta:notice:1." + value
                self.assertEqual(ingest(db, snapshot)[0], 1)
                self.assertEqual(ingest(db, snapshot)[0], 0)
            entries = [ni_event(row["id"].rsplit(":", 1)[1]) for row in read_archive(db, 10)["items"]]
            self.assertEqual(len(entries), 7)
            entries.sort(key=lambda row: row["sequence"])
            self.assertIsNone(entries[0]["issue_mismatch"])
            self.assertTrue(entries[4]["issue_mismatch"])
            self.assertTrue(entries[5]["date_mismatch"])
            self.assertFalse(entries[6]["date_mismatch"])
        for invalid in ("2040-03-01", "2040-03-01.A.12.2040-03-04", "2040-03-01.QQ.0.2040-03-04"):
            with self.assertRaises(ValueError):
                ni_event("1.Publicado.12.2040-03-04.-." + invalid)

    def test_baseline_changes_and_reversion(self):
        item = {"subject": f"notice · {NI_STATES['Publicado']}", "received_at": "2040-03-05T00:00:00+00:00"}
        snapshot = {"schema": 1, "country": "ni", "environment": "prod", "organization": "office",
                    "case_binding": ("notice", "a" * 64), "items": [item]}
        with TemporaryDirectory() as directory:
            db = Path(directory) / "watch.sqlite"
            for value, expected in (("12.2040-03-04.-", 1), ("12.2040-03-04.-", 0),
                                    ("13.2040-03-04.-", 1), ("13.2040-03-05.-", 1),
                                    ("13.2040-03-05.15", 1), ("12.2040-03-04.-", 1)):
                item["id"] = f"la-gaceta:notice:1.Publicado.{value}"
                self.assertEqual(ingest(db, snapshot)[0], expected)
            snapshot["case_binding"] = ("notice", "b" * 64)
            with self.assertRaises(ValueError):
                ingest(db, snapshot)
            self.assertEqual(len(read_archive(db, 10)["items"]), 5)
