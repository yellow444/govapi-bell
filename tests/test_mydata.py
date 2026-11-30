import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive


class MyDataArchiveTests(unittest.TestCase):
    def snapshot(self, state="Transmitted invoice matched in myDATA", binding="a" * 64, alias="my-mydata-test"):
        with patch("bell.HTTPConnection") as connect:
            response = connect.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps({"country":"gr", "kind":"AADE development ERP invoice",
                                                     "state":state, "environment":"test", "binding":binding}).encode()
            return provider_snapshot("gr", alias, "local-office", "test", 8765)

    def test_one_match_observed_in_the_same_journal_after_restart(self):
        with TemporaryDirectory() as root:
            db = Path(root) / "bell.db"
            self.assertEqual(ingest(db, self.snapshot("MARK assigned; invoice read-back pending"))[0], 0)
            added, feed = ingest(db, self.snapshot())
            self.assertEqual(added, 1)
            self.assertEqual(feed["items"][0]["id"], "receipt:my-mydata-test:invoice-matched")
            self.assertTrue(feed["items"][0]["received_at"].endswith("+00:00"))
            self.assertEqual(ingest(db, self.snapshot()), (0, feed))
            with self.assertRaises(ValueError):
                ingest(db, self.snapshot(binding="b" * 64))
            self.assertEqual(read_archive(db, 10), feed)

    def test_rejects_legacy_alias_and_unconfirmed_transmission(self):
        for args in ({"alias":"my-prior-mark"}, {"state":"Transmitted invoice present"}, {"binding":""}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.snapshot(**args)
