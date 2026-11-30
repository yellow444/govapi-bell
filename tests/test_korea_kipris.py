from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bell import ingest, read_archive
from korean_document_events import document_snapshot


class KoreanObservationTests(unittest.TestCase):
    def test_repeat_source_scope_and_immutable_day(self):
        status = {"country": "kr", "kind": "KIPRISPlus patent document", "source": "KIPRISPlus publisher example",
                  "state": "Decision to grant dispatched", "document_date": "2025-01-02", "binding": "a" * 64,
                  "environment": "demo"}
        snap = lambda value: document_snapshot(value, "my-document", "test-office", "demo")
        with TemporaryDirectory() as temp:
            db = Path(temp) / "bell.db"
            count, archive = ingest(db, snap(status))
            self.assertEqual(count, 1)
            self.assertEqual(ingest(db, snap(status)), (0, archive))
            self.assertEqual(read_archive(db, 1), archive)
            for change in ({"binding": "b" * 64}, {"document_date": "2025-01-03"}, {"source": "KIPRISPlus API"},
                           {"environment": "prod"}, {"state": "Delivered"}):
                with self.assertRaises(ValueError):
                    ingest(db, snap({**status, **change}))
