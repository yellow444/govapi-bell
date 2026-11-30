import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import BANGLADESH_AWARD, status_code


class BangladeshBellTests(unittest.TestCase):
    def test_notification_and_signing_dates_are_immutable(self):
        value = {"country": "bd", "environment": "prod", "binding": "a" * 64, "code": status_code(BANGLADESH_AWARD),
                 "notification_date": "2026-01-02", "contract_signing_date": "2026-01-04"}
        with TemporaryDirectory() as tmp, patch("bell.HTTPConnection") as connect:
            response = connect.return_value.getresponse.return_value
            response.status = 200
            db = Path(tmp) / "award.db"

            def poll(fields):
                response.read.return_value = json.dumps(fields).encode()
                return ingest(db, provider_snapshot("bd", "my-award", "my-office", "prod", 8765))

            added, archive = poll(value)
            self.assertEqual(added, 1)
            self.assertEqual(archive["items"][0]["id"], "bppa:my-award:2026-01-02.2026-01-04")
            self.assertEqual(poll(value), (0, archive))
            for changes in ({"contract_signing_date": "2026-01-05"}, {"notification_date": "2026-02-30"},
                            {"binding": "b" * 64}, {"notification_date": "2026-01-06"}):
                with self.assertRaises(ValueError):
                    poll(value | changes)
            self.assertEqual(read_archive(db, 10), archive)
