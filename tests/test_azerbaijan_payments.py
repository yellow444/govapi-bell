import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import AZ_STATES, status_code


class CentralBankArchiveTests(unittest.TestCase):
    def snapshot(self, kind="issued", day="2024-01-06", binding="a" * 64):
        field = "licence_issue_date" if kind == "issued" else "licence_revocation_date"
        status = {"country": "az", "environment": "prod", "binding": binding,
                  "code": status_code(AZ_STATES[kind]), field: day}
        with patch("bell.HTTPConnection") as api:
            reply = api.return_value.getresponse.return_value
            reply.status = 200
            reply.read.return_value = json.dumps(status).encode()
            return provider_snapshot("az", "my-licence", "office", "prod", 8765)

    def test_first_observation_and_binding(self):
        for kind in AZ_STATES:
            with self.subTest(event=kind), TemporaryDirectory() as directory:
                path = Path(directory) / "archive.sqlite"
                added, feed = ingest(path, self.snapshot(kind))
                self.assertEqual(added, 1)
                self.assertEqual(ingest(path, self.snapshot(kind)), (0, feed))
                self.assertEqual(read_archive(path, 10), feed)
                for changed in (self.snapshot(kind, day="2024-01-07"), self.snapshot(kind, binding="b"*64)):
                    with self.assertRaises(ValueError):
                        ingest(path, changed)
