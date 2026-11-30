import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive


class SummaryArchiveTests(TestCase):
    def test_pending_then_rejected_and_idempotent(self):
        state = {"kind": "fiscal batch processing", "country": "pe", "environment": "test",
                 "binding": "c" * 64, "state": "Processing", "cdr_state": "Pending"}
        with TemporaryDirectory() as directory, patch("bell.HTTPConnection") as transport:
            db = Path(directory) / "bell.db"
            response = transport.return_value.getresponse.return_value
            response.status = 200

            def poll():
                response.read.return_value = json.dumps(state).encode()
                return ingest(db, provider_snapshot("pe", "daily-summary", "local-office", "test", 8765))

            self.assertEqual(poll()[1]["items"], [])
            state.update(state="Processed with errors", cdr_state="Rejected", cdr_date="2099-01-03")
            added, first = poll()
            self.assertEqual(added, 1)
            self.assertEqual(poll(), (0, first))
            for change in ({"cdr_state": "Accepted"}, {"cdr_state": "Unconfirmed"}, {"cdr_date": "2099-01-04"},
                           {"binding": "d" * 64}):
                with patch.dict(state, change), self.assertRaises(ValueError):
                    poll()
                self.assertEqual(read_archive(db, 5), first)
