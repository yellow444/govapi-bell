import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import TL_GRANT, status_code


class BankLicenceNoticeTests(unittest.TestCase):
    def snapshot(self, **changes):
        status = {"country": "tl", "environment": "prod", "binding": "a" * 64,
                  "code": status_code(TL_GRANT), "notice_published_on": "2099-05-04", **changes}
        with patch("bell.HTTPConnection") as client:
            response = client.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(status).encode()
            return provider_snapshot("tl", "my-notice", "office", "prod", 8765)

    def test_repeat_keeps_observation_and_source_date(self):
        with TemporaryDirectory() as directory:
            db = Path(directory) / "notices.sqlite"
            added, feed = ingest(db, self.snapshot())
            self.assertEqual(added, 1)
            self.assertEqual(feed["case_binding"], ["my-notice", "a" * 64])
            self.assertEqual(ingest(db, self.snapshot()), (0, feed))
            self.assertEqual(feed["items"][0]["id"], "bctl-grant:my-notice:2099-05-04")
            for change in ({"notice_published_on": "2099-05-05"}, {"notice_published_on": "2099-02-30"},
                           {"binding": "b" * 64}):
                with self.assertRaises(ValueError):
                    ingest(db, self.snapshot(**change))
            self.assertEqual(read_archive(db, 10), feed)
