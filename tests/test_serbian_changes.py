from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bell import ingest, read_archive
from serbian_invoice_changes import invoice_snapshot


class SefArchiveTests(unittest.TestCase):
    def test_distinct_events_at_the_same_time_and_conflicting_replay(self):
        event = {"type":"Sent", "timestamp":"2025-05-01T12:00:00.0000001", "key":"a"*64}
        status = {"country":"rs", "environment":"test", "kind":"SEF sales invoice", "change_date":"2025-05-01",
                  "binding":"b"*64, "events":[event, {**event, "key":"c"*64}]}
        with TemporaryDirectory() as temp:
            db = Path(temp)/"bell.sqlite"
            def poll():
                return ingest(db, invoice_snapshot(status, "sample-invoice", "office", "test"))
            added, first = poll()
            self.assertEqual(added, 2)
            self.assertEqual(poll(), (0, first))
            self.assertEqual(read_archive(db, 25), first)
            status["events"] = [{**event, "type":"Paid"}]
            with self.assertRaises(ValueError):
                poll()
            status.update(binding="d"*64, events=[])
            with self.assertRaises(ValueError):
                poll()
            self.assertEqual(read_archive(db, 25), first)
