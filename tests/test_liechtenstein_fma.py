import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import LI_TRUST, status_code


class FmaArchiveTests(unittest.TestCase):
    def snapshot(self, **changes):
        status = {"country": "li", "environment": "prod", "binding": "a" * 64,
                  "code": status_code(LI_TRUST["full"]), "licence_change_date": "2099-04-12",
                  "report_as_of": "2099-06-30", **changes}
        with patch("bell.HTTPConnection") as client:
            reply = client.return_value.getresponse.return_value
            reply.status = 200
            reply.read.return_value = json.dumps(status).encode()
            return provider_snapshot("li", "my-licence", "office", "prod", 8765)

    def test_dates_and_outcome_belong_to_one_observation(self):
        with TemporaryDirectory() as directory:
            db = Path(directory) / "watch.sqlite"
            first, feed = ingest(db, self.snapshot())
            self.assertEqual(first, 1)
            self.assertEqual(ingest(db, self.snapshot()), (0, feed))
            for changes in ({"licence_change_date": "2099-04-13"}, {"code": status_code(LI_TRUST["restricted"])},
                            {"binding": "b" * 64}, {"report_as_of": "2099-09-30"}):
                with self.subTest(), self.assertRaises(ValueError):
                    ingest(db, self.snapshot(**changes))
            self.assertEqual(read_archive(db, 10), feed)
