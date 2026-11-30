import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import LAOREG_LISTED, status_code


class LaoRegistrationObservations(unittest.TestCase):
    def snapshot(self, **change):
        status = {"country":"la", "environment":"prod", "binding":"a"*64, "code":status_code(LAOREG_LISTED),
                  "authorization_date":"2099-01-05", "expiry_date":"2099-12-31", **change}
        with patch("bell.HTTPConnection") as conn:
            reply = conn.return_value.getresponse.return_value
            reply.status = 200
            reply.read.return_value = json.dumps(status).encode()
            return provider_snapshot("la", "my-product", "office", "prod", 8765)

    def test_date_pair_deduplicated_and_new_printed_dates_retained(self):
        with TemporaryDirectory() as root:
            db = Path(root) / "observations.sqlite"
            original = self.snapshot()
            first, observed = ingest(db, original)
            self.assertEqual(first, 1)
            self.assertEqual(ingest(db, original), (0, observed))
            self.assertTrue(observed["items"][0]["received_at"].endswith("+00:00"))
            changed = self.snapshot(expiry_date="2101-12-31")
            added, updated = ingest(db, changed)
            self.assertEqual((added, len(updated["items"])), (1,2))
            self.assertEqual(ingest(db, changed), (0, updated))
            with self.assertRaises(ValueError):
                ingest(db, self.snapshot(binding="b"*64))
            self.assertEqual(read_archive(db, 10), updated)

    def test_reject_unusable_date_pair(self):
        for values in ({"expiry_date":"2099-02-30"}, {"authorization_date":"2100-01-01"}, {"expiry_date":None}):
            with self.subTest(values=values), self.assertRaises(ValueError):
                self.snapshot(**values)
