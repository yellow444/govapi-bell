import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import BY_ACTIVE, BY_SPT_ACK, BY_SPT_URL, status_code


class TaxpayerRegistrationTests(unittest.TestCase):
    def snapshot(self, **changes):
        status = {"country": "by", "environment": "prod", "binding": "a" * 64,
                  "code": status_code(BY_ACTIVE), "registration_date": "2099-05-04", **changes}
        with patch("bell.HTTPConnection") as client:
            response = client.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(status).encode()
            return provider_snapshot("by", "my-company", "office", "prod", 8765)

    def test_repeat_keeps_observation_and_source_date(self):
        with TemporaryDirectory() as directory:
            db = Path(directory) / "notices.sqlite"
            added, feed = ingest(db, self.snapshot())
            self.assertEqual(added, 1)
            self.assertEqual(feed["case_binding"], ["my-company", "a" * 64])
            self.assertEqual(ingest(db, self.snapshot()), (0, feed))
            self.assertEqual(feed["items"][0]["id"], "grp-taxpayer:my-company:2099-05-04")
            for change in ({"registration_date": "2099-05-05"}, {"registration_date": "2099-02-30"},
                           {"binding": "b" * 64}):
                with self.assertRaises(ValueError):
                    ingest(db, self.snapshot(**change))
            self.assertEqual(read_archive(db, 10), feed)

class ImportReceiptObservationTests(unittest.TestCase):
    def snapshot(self, mode="specimen", **changes):
        status = {"country": "by", "environment": "specimen", "environment_source": "operator-declared",
                  "binding": "f" * 64, "state": BY_SPT_ACK, "receipt_time_local": "2099-05-04 10:11:12", **changes}
        with patch("bell.HTTPConnection") as client:
            response = client.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(status).encode()
            return provider_snapshot("by", "my-import", "office", mode, 8765, by_import=True)

    def test_receipt_time_environment_and_first_observation(self):
        for env in ("specimen", "test", "prod"):
            with TemporaryDirectory() as directory:
                db = Path(directory) / "notices.sqlite"
                snapshot = self.snapshot(env, environment=env)
                added, feed = ingest(db, snapshot)
                self.assertEqual(added, 1)
                self.assertEqual(feed["environment"], env)
                self.assertEqual(feed["environment_source"], "operator-declared")
                self.assertEqual(feed["source_url"], BY_SPT_URL)
                self.assertEqual(feed["items"][0]["id"], "spt-import:my-import:20990504101112")
                self.assertEqual(ingest(db, snapshot), (0, feed))
                self.assertEqual(read_archive(db, 10), feed)
                with self.assertRaises(ValueError):
                    ingest(db, self.snapshot(env, environment=env, receipt_time_local="2099-05-04 12:00:00"))

    def test_mismatch_and_wrong_workflow(self):
        for change in ({"environment": "test"}, {"environment_source": "provider-confirmed"},
                       {"receipt_time_local": "2099-02-30 10:00:00"},
                       {"receipt_time_local": "2099-01-01T10:00:00Z"}, {"state": BY_ACTIVE}):
            with self.subTest(), self.assertRaises(ValueError):
                self.snapshot(**change)
