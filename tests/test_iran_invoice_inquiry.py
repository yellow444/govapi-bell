import json
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import IR_FAILED, IR_SOURCE, IR_SUCCESS, IR_URL, status_code


class IranInvoiceObservations(TestCase):
    def snapshot(self, alias, state, binding, environment="specimen", **extra):
        body = {"country": "ir", "environment": environment, "environment_source": "operator-declared",
                "binding": binding, "code": status_code(state), **extra}
        with patch("bell.HTTPConnection") as connector:
            response = connector.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(body).encode()
            return provider_snapshot("ir", alias, "one-office", environment, 8765)

    def test_two_independent_invoices_keep_their_first_local_read(self):
        cases = (("failed", IR_FAILED, "a" * 64), ("signed", IR_SUCCESS, "b" * 64))
        with TemporaryDirectory() as folder:
            for alias, state, binding in cases:
                db = Path(folder) / (alias + ".sqlite")
                snap = self.snapshot(alias, state, binding)
                added, feed = ingest(db, snap)
                self.assertEqual(added, 1)
                self.assertEqual((feed["source"], feed["source_url"]), (IR_SOURCE, IR_URL))
                self.assertEqual(feed["environment_source"], "operator-declared")
                item, = feed["items"]
                self.assertEqual(item["subject"], alias + " · " + state)
                self.assertEqual(datetime.fromisoformat(item["received_at"]).utcoffset(), timedelta())
                self.assertEqual(ingest(db, self.snapshot(alias, state, binding)), (0, feed))
                other = IR_SUCCESS if state == IR_FAILED else IR_FAILED
                for bad in (self.snapshot(alias, other, binding), self.snapshot(alias, state, "c" * 64),
                            self.snapshot(alias, state, binding, "test")):
                    with self.assertRaises(ValueError):
                        ingest(db, bad)
                self.assertEqual(read_archive(db, 10), feed)

    def test_only_recognized_retained_states_and_declared_environment(self):
        for extra in ({"environment_source": "inferred"}, {"code": "buyer-approved"}, {"country": "zz"}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                self.snapshot("invoice", IR_FAILED, "a" * 64, **extra)
        with self.assertRaises(ValueError):
            self.snapshot("invoice", IR_SUCCESS, "a" * 64, "demo")
