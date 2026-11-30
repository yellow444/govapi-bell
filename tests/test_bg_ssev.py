import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive


ALIAS = "my-ssev-test"
BINDING = "a" * 64
OPENED = "2099-03-17T08:05:12.1234567"


class SsevArchiveTests(unittest.TestCase):
    def snapshot(self, **status):
        payload = {"country":"bg", "environment":"test", "kind":"SSeV TEST institutional message",
                   "binding":BINDING, "state":"Sent", **status}
        with patch("bell.HTTPConnection") as connect:
            response = connect.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(payload).encode()
            return provider_snapshot("bg", ALIAS, "local-office", "test", 8765)

    def test_pending_opened_repeat_and_conflicting_evidence(self):
        with TemporaryDirectory() as directory:
            database = Path(directory) / "messages.db"
            self.assertEqual(ingest(database, self.snapshot())[0], 0)
            observed = self.snapshot(state="Opened by recipient", opened_at=OPENED)
            added, feed = ingest(database, observed)
            self.assertEqual(added, 1)
            self.assertEqual(feed["case_binding"], [ALIAS, BINDING])
            self.assertTrue(feed["items"][0]["subject"].endswith(OPENED))
            self.assertTrue(feed["items"][0]["received_at"].endswith("+00:00"))
            self.assertEqual(ingest(database, observed), (0, feed))
            for changed in (self.snapshot(binding="b"*64), self.snapshot(state="Opened by recipient", opened_at=OPENED+"Z")):
                with self.assertRaises(ValueError):
                    ingest(database, changed)
            self.assertEqual(read_archive(database, 10), feed)

    def test_only_matched_openings_have_a_date(self):
        for details in ({"state":"Opened by recipient"}, {"opened_at":OPENED}, {"state":"Opened by recipient","opened_at":"2099-02-30T12:13:14"}):
            with self.subTest(details=details), self.assertRaises(ValueError):
                self.snapshot(**details)
