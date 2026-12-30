import hashlib
from pathlib import Path
import tempfile
import unittest

from bell import ingest
from public_case_watch import liberia_decision_key


class DecisionWatchTests(unittest.TestCase):
    def test_changes_and_binding(self):
        binding = hashlib.sha256(b"lr|award:1670").hexdigest()
        snapshot = {"schema": 1, "country": "lr", "organization": "office", "environment": "prod",
                    "case_binding": ("coupon", binding)}
        first = {"tender_id": "49327", "award_id": "1670", "status": "active",
                 "description": None, "value": {"amount": 10, "currency": "USD"}}
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "watch.sqlite"

            def poll(row):
                snapshot["items"] = [{"id": "ppcc-decision:coupon:1." + liberia_decision_key(row),
                                      "subject": "coupon · PPCC award decision",
                                      "received_at": "2026-12-30T00:00:00Z"}]
                return len(ingest(db, snapshot)[1]["items"])

            self.assertEqual(poll(first), 1)
            self.assertEqual(poll(first), 1)
            self.assertEqual(poll(dict(first, description="Fuel\nCoupons")), 2)
            self.assertEqual(poll(dict(first, status="cancelled")), 3)
            self.assertEqual(poll(dict(first, value={"amount": 11, "currency": "USD"})), 4)
            self.assertEqual(poll(first), 5)
            with self.assertRaises(ValueError):
                poll(dict(first, tender_id="123"))
            with self.assertRaises(ValueError):
                poll(dict(first, award_id="1669"))
