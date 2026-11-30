import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import MACAO_AWARD, MACAO_SOURCE, status_code


class MacaoDsalArchiveTests(unittest.TestCase):
    def test_observe_same_document_once_and_reject_alias_reassignment(self):
        with TemporaryDirectory() as tmp, patch("bell.HTTPConnection") as connection:
            db = Path(tmp) / "award.db"
            response = connection.return_value.getresponse.return_value
            response.status = 200

            def poll(digest):
                response.read.return_value = json.dumps({"country": "mo", "environment": "prod",
                                                         "code": status_code(MACAO_AWARD), "binding": digest}).encode()
                return ingest(db, provider_snapshot("mo", "my-award", "office", "prod", 8765))

            inserted, original = poll("1" * 64)
            self.assertEqual((inserted, original["source"]), (1, MACAO_SOURCE))
            self.assertEqual(poll("1" * 64), (0, original))
            with self.assertRaises(ValueError):
                poll("2" * 64)
            self.assertEqual(read_archive(db, 10), original)
