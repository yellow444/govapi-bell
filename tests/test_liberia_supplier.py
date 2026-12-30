import hashlib
import tempfile
from pathlib import Path

from bell import ingest
import unittest

from public_case_watch import liberia_supplier_key


def award():
    return {"id": "7", "status": "active", "date": "2026-01-01T00:00:00Z",
            "value": {"amount": 10, "currency": "USD"},
            "suppliers": [{"id": "1195", "name": "PETRO TRADE INC"}]}


class SupplierHistoryTest(unittest.TestCase):
    def test_duplicate_award(self):
        row = dict(award(), tender_id="11")
        with self.assertRaises(ValueError):
            liberia_supplier_key({"supplier_id": "1195", "awards": [row, row]})

    def test_changes_and_replay(self):
        snapshot = {"schema": 1, "country": "lr", "organization": "office", "environment": "prod",
                    "case_binding": ("petro", hashlib.sha256(b"lr|supplier:1195").hexdigest())}
        row = dict(award(), tender_id="11")
        changed = dict(row, status="cancelled", value={"amount": 11, "currency": "USD"})
        with tempfile.TemporaryDirectory() as tmp:
            for rows, count in [([row], 1), ([row], 1), ([changed], 2), ([row], 3), ([], 4)]:
                token = liberia_supplier_key({"supplier_id": "1195", "awards": rows})
                snapshot["items"] = [{"id": "ppcc-supplier:petro:1." + token,
                                      "subject": "petro · PPCC supplier awards",
                                      "received_at": "2026-12-30T00:00:00Z"}]
                _, feed = ingest(Path(tmp) / "watch.sqlite", snapshot)
                self.assertEqual(len(feed["items"]), count)
