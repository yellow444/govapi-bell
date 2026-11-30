from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from bell import MY_PILOT_ALIAS, ingest, read_archive


class MyInvoisArchiveTests(unittest.TestCase):
    def test_export_replays_only_the_original_local_invoice(self):
        with TemporaryDirectory() as directory:
            db = Path(directory) / "bell.db"
            original = {"schema": 1, "country": "my", "organization": "test-office", "environment": "test",
                        "case_binding": (MY_PILOT_ALIAS, "a" * 64),
                        "items": [{"id": "synthetic-event", "subject": "synthetic",
                                   "received_at": "2025-03-14T08:09:10+00:00"}]}
            added, export = ingest(db, original)
            self.assertEqual(added, 1)
            self.assertEqual(export["case_binding"], "a" * 64)
            self.assertEqual(read_archive(db, 1), export)
            self.assertEqual(ingest(db, original), (0, export))
            for replacement in [(MY_PILOT_ALIAS, "b" * 64), ("other", "a" * 64)]:
                with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                    ingest(db, {**original, "case_binding": replacement})
                self.assertEqual(read_archive(db, 1), export)
            with closing(sqlite3.connect(db)) as connection, connection:
                connection.execute("DELETE FROM public_cases")
            with self.assertRaisesRegex(ValueError, "binding"):
                read_archive(db, 1)
            with self.assertRaisesRegex(ValueError, "binding"):
                ingest(db, original)
