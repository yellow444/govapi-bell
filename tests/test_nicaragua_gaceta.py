from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bell import ingest, read_archive
from public_case_watch import NI_STATES


class PublicationTests(unittest.TestCase):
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
