import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive


class NavObservationTests(unittest.TestCase):
    def test_each_observed_state_once_for_one_report_and_organization(self):
        status = {"country": "hu", "environment": "test", "kind": "invoice report processing",
                  "source": "NAV Online Invoice TEST · selected invoice report",
                  "state": "PROCESSING", "binding": "a" * 64, "events": []}
        with TemporaryDirectory() as temp, patch("bell.HTTPConnection") as connection:
            db = Path(temp) / "bell.db"
            response = connection.return_value.getresponse.return_value
            response.status = 200

            def poll(organization="office"):
                response.read.return_value = json.dumps(status).encode()
                snapshot = provider_snapshot("hu", "my-report", organization, "test", 1234)
                return ingest(db, snapshot)

            count, first = poll()
            self.assertEqual(count, 1)
            self.assertEqual(poll(), (0, first))
            status["state"] = "DONE"
            count, latest = poll()
            self.assertEqual(count, 1)
            self.assertEqual(len(latest["items"]), 2)
            self.assertEqual(poll(), (0, latest))
            with self.assertRaises(ValueError):
                poll("another-office")
            for k, v in (("binding", "b" * 64), ("state", "Delivered"), ("environment", "prod")):
                with patch.dict(status, {k: v}), self.assertRaises(ValueError):
                    poll()
            self.assertEqual(read_archive(db, 25), latest)
