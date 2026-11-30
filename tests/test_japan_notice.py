import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive


def snapshot(listed, binding):
    with patch("bell.HTTPConnection") as connection:
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = json.dumps({"country":"jp", "kind":"e-Gov verification application",
                                                 "environment":"test", "binding":binding,
                                                 "selected_notice_listed":listed}).encode()
        return provider_snapshot("jp", "local-case", "local-office", "test", 8765)


class JapanNoticeTests(unittest.TestCase):
    def test_empty_then_listed_then_repeated_and_rebound(self):
        with TemporaryDirectory() as folder:
            db = Path(folder) / "bell.db"
            self.assertEqual(ingest(db, snapshot(False, "a"*64))[0], 0)
            added, first = ingest(db, snapshot(True, "a"*64))
            self.assertEqual(added, 1)
            self.assertEqual(ingest(db, snapshot(True, "a"*64)), (0, first))
            self.assertEqual(read_archive(db, 10), first)
            with self.assertRaisesRegex(ValueError, "different"):
                ingest(db, snapshot(True, "b"*64))
            self.assertEqual(read_archive(db, 10), first)
