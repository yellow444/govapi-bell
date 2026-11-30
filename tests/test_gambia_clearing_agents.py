from datetime import datetime, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import GM_LISTED, GM_SOURCE, GM_URL, status_code


class GambiaObservationTests(TestCase):
    def snapshot(self, alias="my-agent", binding="a" * 64, code=None, environment="prod"):
        with patch("bell.HTTPConnection") as connection:
            response = connection.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps({
                "country": "gm", "environment": "prod", "binding": binding,
                "code": status_code(GM_LISTED) if code is None else code,
            }).encode()
            return provider_snapshot("gm", alias, "my-office", environment, 8765)

    def test_one_local_observation_keeps_its_time_and_binding(self):
        with TemporaryDirectory() as directory:
            db = Path(directory) / "one.sqlite"
            count, feed = ingest(db, self.snapshot())
            self.assertEqual(count, 1)
            self.assertEqual(feed["source"], GM_SOURCE)
            self.assertEqual(feed["source_url"], GM_URL)
            item, = feed["items"]
            self.assertEqual(datetime.fromisoformat(item["received_at"]).utcoffset(), timedelta())
            self.assertIn(GM_LISTED, item["subject"])
            self.assertEqual(ingest(db, self.snapshot()), (0, feed))
            for replacement in (self.snapshot(binding="b" * 64), self.snapshot(alias="my-other")):
                with self.assertRaises(ValueError):
                    ingest(db, replacement)
            self.assertEqual(read_archive(db, 10), feed)

    def test_unknown_status_or_test_environment_cannot_create_a_notice(self):
        for args in ({"code": "licence-issued"}, {"environment": "test"}):
            with self.subTest(), self.assertRaises(ValueError):
                self.snapshot(**args)
