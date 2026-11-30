import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import LC_MANAGED, LC_URL, status_code


class FsraArchiveTests(unittest.TestCase):
    def snapshot(self, business="general", binding="a"*64, alias="my-insurer"):
        with patch("bell.HTTPConnection") as client:
            response = client.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps({"country": "lc", "environment": "prod", "binding": binding,
                    "code": status_code(LC_MANAGED), "business_class": business}).encode()
            return provider_snapshot("lc", alias, "one-insurer", "prod", 8765)

    def test_repeat_and_changed_observations(self):
        with TemporaryDirectory() as directory:
            db = Path(directory) / "one.sqlite"
            first, feed = ingest(db, self.snapshot())
            self.assertEqual(first, 1)
            self.assertEqual(ingest(db, self.snapshot()), (0, feed))
            self.assertEqual(feed["source_url"], LC_URL)
            for changed in ({"business":"life-accident"}, {"binding":"b"*64}, {"alias":"my-other"}):
                with self.subTest(), self.assertRaises(ValueError):
                    ingest(db, self.snapshot(**changed))
            self.assertEqual(read_archive(db, 10), feed)
