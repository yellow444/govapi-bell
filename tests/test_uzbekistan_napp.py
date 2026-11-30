import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import UZ_REISSUE, status_code


class NappArchiveTests(unittest.TestCase):
    def snapshot(self, **changes):
        status = {"country": "uz", "environment": "prod", "binding": "a" * 64,
                  "code": status_code(UZ_REISSUE["address"]), "order_date": "2024-04-09",
                  "licence_issue_date": "2024-04-12", **changes}
        with patch("bell.HTTPConnection") as client:
            reply = client.return_value.getresponse.return_value
            reply.status = 200
            reply.read.return_value = json.dumps(status).encode()
            return provider_snapshot("uz", "my-exchange", "office", "prod", 8765)

    def test_deduplicate_and_check_selected_order(self):
        with TemporaryDirectory() as directory:
            db = Path(directory) / "watch.sqlite"
            added, feed = ingest(db, self.snapshot())
            self.assertEqual(added, 1)
            self.assertEqual(ingest(db, self.snapshot()), (0, feed))
            for change in ({"order_date": "2024-04-11"}, {"licence_issue_date": "2024-04-13"},
                           {"code": status_code(UZ_REISSUE["reorganization"])}, {"binding": "b" * 64}):
                with self.subTest(), self.assertRaises(ValueError):
                    ingest(db, self.snapshot(**change))
            self.assertEqual(read_archive(db, 10), feed)
