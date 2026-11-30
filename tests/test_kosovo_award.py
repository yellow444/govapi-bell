from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import unittest

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import KOSOVO_AWARD, KOSOVO_SOURCE, status_code


class KosovoAwardTests(unittest.TestCase):
    def test_first_observation_and_fixed_source(self):
        with TemporaryDirectory() as directory, patch("bell.HTTPConnection") as connection:
            db = Path(directory) / "office.sqlite"
            response = connection.return_value.getresponse.return_value
            response.status = 200

            def poll(digest, day):
                response.read.return_value = json.dumps({"country": "xk", "environment": "prod", "binding": digest,
                    "code": status_code(KOSOVO_AWARD), "award_date": day}).encode()
                return ingest(db, provider_snapshot("xk", "my-award", "office", "prod", 8765))

            added, feed = poll("a"*64, "2099-02-19")
            self.assertEqual((added, feed["source"]), (1, KOSOVO_SOURCE))
            self.assertEqual(poll("a"*64, "2099-02-19"), (0, feed))
            self.assertEqual(read_archive(db, 5), feed)
            for digest, day in (("b"*64, "2099-02-19"), ("a"*64, "2099-02-20"), ("a"*64, "2099-02-30"), ("a"*64, "bad")):
                with self.assertRaises(ValueError):
                    poll(digest, day)
            self.assertEqual(read_archive(db, 5), feed)
