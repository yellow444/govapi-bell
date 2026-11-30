import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import KW_EMONEY, KW_URL, status_code


class KuwaitObservationTests(unittest.TestCase):
    def snapshot(self, index, binding="a" * 64, alias="my-provider"):
        with patch("bell.HTTPConnection") as client:
            reply = client.return_value.getresponse.return_value
            reply.status = 200
            reply.read.return_value = json.dumps({"country": "kw", "environment": "prod",
                "code": status_code(KW_EMONEY[index]), "binding": binding}).encode()
            return provider_snapshot("kw", alias, "one-office", "prod", 8765)

    def test_first_observation_per_class_and_fixed_record(self):
        with TemporaryDirectory() as directory:
            db = Path(directory) / "one.sqlite"
            added, feed = ingest(db, self.snapshot(0))
            self.assertEqual(added, 1)
            self.assertEqual(ingest(db, self.snapshot(0)), (0, feed))
            added, both = ingest(db, self.snapshot(1))
            self.assertEqual(added, 1)
            self.assertEqual(len(both["items"]), 2)
            self.assertEqual(both["source_url"], KW_URL)
            self.assertEqual(ingest(db, self.snapshot(0)), (0, both))
            for snapshot in (self.snapshot(0, binding="b" * 64), self.snapshot(0, alias="other")):
                with self.assertRaises(ValueError):
                    ingest(db, snapshot)
            self.assertEqual(read_archive(db, 10), both)
