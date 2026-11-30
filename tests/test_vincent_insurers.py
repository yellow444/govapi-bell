import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import VC_INSURANCE, status_code, vc_period


class InsuranceObservations(unittest.TestCase):
    def snapshot(self, year, **changes):
        status = {"country": "vc", "environment": "prod", "binding": "a" * 64,
                  "code": status_code(VC_INSURANCE["general"]), **vc_period(year), **changes}
        with patch("bell.HTTPConnection") as client:
            reply = client.return_value.getresponse.return_value
            reply.status = 200
            reply.read.return_value = json.dumps(status).encode()
            return provider_snapshot("vc", "my-insurer", "office", "prod", 8765)

    def test_archive_first_observation_per_license_year(self):
        with TemporaryDirectory() as directory:
            db = Path(directory) / "bell.sqlite"
            for total, year in enumerate(("2098", "2099"), start=1):
                snapshot = self.snapshot(year)
                added, feed = ingest(db, snapshot)
                self.assertEqual((added, len(feed["items"])), (1, total))
                self.assertEqual(ingest(db, self.snapshot(year)), (0, feed))
                self.assertEqual(read_archive(db, 10), feed)
            with self.assertRaises(ValueError):
                ingest(db, self.snapshot("2099", binding="b" * 64))
            with self.assertRaises(ValueError):
                self.snapshot("2099", licence_period_end="2100-12-31")
