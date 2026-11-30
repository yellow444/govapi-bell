import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive


class AnafBellTests(TestCase):
    def test_pending_then_matched_receipt_stays_on_one_invoice(self):
        alias = "my-anaf-test"
        state = {"kind": "ANAF TEST sales invoice", "country": "ro", "environment": "test",
                 "binding": "a"*64, "state": "Processing", "receipt_matched": False}
        with TemporaryDirectory() as directory, patch("bell.HTTPConnection") as conn:
            db = Path(directory, "archive.db")
            reply = conn.return_value.getresponse.return_value
            reply.status = 200
            def poll():
                reply.read.return_value = json.dumps(state).encode()
                ingest(db, provider_snapshot("ro", alias, "local-office", "test", 8765))
                return read_archive(db, 10)
            self.assertFalse(poll()["items"])
            state.update(state="Invoice validated and processed", receipt_matched=True)
            first = poll()
            self.assertEqual(len(first["items"]), 1)
            self.assertEqual(poll(), first)
            state["binding"] = "b"*64
            with self.assertRaises(ValueError):
                poll()
