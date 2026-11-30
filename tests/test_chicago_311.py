import json
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import US_SOURCE, US_URL


class Chicago311Observations(TestCase):
    def snapshot(self, code, alias="my-request", binding="a" * 64, environment="prod", http_status=200):
        body = {"country": "us", "environment": "prod", "binding": binding, "code": code}
        with patch("bell.HTTPConnection") as connector:
            connection = connector.return_value
            response = connection.getresponse.return_value
            response.status = http_status
            response.read.return_value = json.dumps(body).encode()
            result = provider_snapshot("us", alias, "one-office", environment, 8765)
            method, target = connection.request.call_args.args[:2]
            self.assertEqual((method, urlsplit(target).path), ("GET", "/api/provider-status"))
            self.assertEqual(parse_qs(urlsplit(target).query), {"country": ["us"], "reference": [alias], "watch": ["1"]})
            return result

    def test_one_first_observation_per_state_and_bound_case(self):
        with TemporaryDirectory() as private:
            db = Path(private) / "one.sqlite"
            for code, expected in (("open", 1), ("open", 0), ("completed", 1), ("open", 0),
                                   ("canceled", 1), ("closed", 1), ("completed", 0)):
                added, feed = ingest(db, self.snapshot(code))
                self.assertEqual(added, expected)
                if len(feed["items"]) == 1 and added:
                    first = feed["items"][0]
            self.assertEqual((feed["source"], feed["source_url"]), (US_SOURCE, US_URL))
            self.assertEqual(feed["case_binding"], ["my-request", "a" * 64])
            self.assertEqual(len(feed["items"]), 4)
            self.assertIn(first, feed["items"])
            for item in feed["items"]:
                self.assertEqual(datetime.fromisoformat(item["received_at"]).utcoffset(), timedelta())
            self.assertEqual(read_archive(db, 10), feed)
            for different in (self.snapshot("open", alias="different-case"), self.snapshot("open", binding="b" * 64)):
                with self.assertRaises(ValueError):
                    ingest(db, different)
            self.assertEqual(read_archive(db, 10), feed)

    def test_unavailable_live_result_or_unknown_state_is_rejected(self):
        with self.assertRaises(ValueError):
            self.snapshot("pending")
        with self.assertRaises(ValueError):
            self.snapshot("open", environment="test")
        with self.assertRaises(ValueError):
            self.snapshot("closed", binding="")
        with self.assertRaises(ValueError):
            self.snapshot("open", http_status=400)
