import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import MH_ACTIVE, mh_observation, status_code


class MarshallArchiveTests(unittest.TestCase):
    def snapshot(self, **changes):
        status = {"country": "mh", "environment": "prod", "code": status_code(MH_ACTIVE),
                  "binding": "a" * 64, "existence_date": "2092-06-19", "report_as_of": "2099-12-01T12:30:01Z", **changes}
        with patch("bell.HTTPConnection") as connection:
            response = connection.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(status).encode()
            return provider_snapshot("mh", "my-report", "office", "prod", 8765)

    def test_repeat_preserves_first_observation_and_both_registry_times(self):
        with TemporaryDirectory() as directory:
            db = Path(directory) / "reports.sqlite"
            added, feed = ingest(db, self.snapshot())
            self.assertEqual(added, 1)
            self.assertEqual(ingest(db, self.snapshot()), (0, feed))
            key = feed["items"][0]["id"].split(":")[-1]
            self.assertEqual(mh_observation(key), {"status": MH_ACTIVE, "existence_date": "2092-06-19", "report_as_of": "2099-12-01T12:30:01Z"})
            for change in ({"existence_date": "2091-01-01"}, {"report_as_of": "2099-12-01T12:30:02Z"}, {"binding": "b"*64}):
                with self.assertRaises(ValueError):
                    ingest(db, self.snapshot(**change))
            self.assertEqual(read_archive(db, 10), feed)
