import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import SC_STATE, status_code


class DealerObservationTests(unittest.TestCase):
    def notice(self, **changes):
        state = {"country": "sc", "environment": "prod", "binding": "a" * 64, "code": status_code(SC_STATE),
                 "surrender_effective_on": "2025-01-21", "notice_published_on": "2025-01-22", **changes}
        with patch("bell.HTTPConnection") as api:
            response = api.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(state).encode()
            return provider_snapshot("sc", "our-notice", "office", "prod", 8765)

    def test_dates_and_organization_observation(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "archive.sqlite"
            added, original = ingest(path, self.notice())
            self.assertEqual(added, 1)
            self.assertEqual(ingest(path, self.notice()), (0, original))
            for fields in ({"surrender_effective_on": "2025-01-20"}, {"notice_published_on": "2025-01-23"},
                           {"binding": "b" * 64}):
                with self.subTest(), self.assertRaises(ValueError):
                    ingest(path, self.notice(**fields))
            self.assertEqual(read_archive(path, 10), original)
