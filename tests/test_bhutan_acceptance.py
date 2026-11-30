import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import BHUTAN_ACCEPTED, BHUTAN_SOURCE, status_code


class BhutanArchiveTests(unittest.TestCase):
    def test_observe_one_letter_and_keep_the_organization_archive_bound(self):
        with TemporaryDirectory() as tmp, patch("bell.HTTPConnection") as connection:
            db = Path(tmp) / "letter.db"
            response = connection.return_value.getresponse.return_value
            response.status = 200

            def poll(binding):
                response.read.return_value = json.dumps({"country": "bt", "environment": "prod",
                    "code": status_code(BHUTAN_ACCEPTED), "binding": binding}).encode()
                return ingest(db, provider_snapshot("bt", "my-bid", "office", "prod", 8765))

            added, archive = poll("1" * 64)
            self.assertEqual((added, archive["source"]), (1, BHUTAN_SOURCE))
            self.assertEqual(poll("1" * 64), (0, archive))
            self.assertEqual(len(archive["items"]), 1)
            with self.assertRaises(ValueError):
                poll("2" * 64)
            self.assertEqual(read_archive(db, 10), archive)
