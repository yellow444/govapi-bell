import hashlib
from pathlib import Path
import tempfile
import unittest

from bell import ingest
from public_case_watch import liberia_buyer_key, liberia_buyer_awards_key


class BuyerWatchTests(unittest.TestCase):
    def test_buyer_awards(self):
        binding = hashlib.sha256(b"lr|buyer-awards:1005").hexdigest()
        snapshot = {"schema": 1, "country": "lr", "organization": "office", "environment": "prod",
                    "case_binding": ("revenue", binding)}
        first = {"tender_id": "1", "id": "7", "status": "active", "date": "2026-01-01T00:00:00Z",
                 "value": {"amount": 10, "currency": "USD"}, "suppliers": [{"id": "5", "name": "Supplier"}]}
        second = dict(first, id="8")
        changed = dict(first, status="cancelled", value={"amount": 11, "currency": "USD"},
                       suppliers=[{"id": "6", "name": "Other supplier"}])
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "watch.sqlite"

            def poll(rows, buyer="1005"):
                token = liberia_buyer_awards_key({"buyer_id": buyer, "awards": rows})
                snapshot["items"] = [{"id": "ppcc-buyer-awards:revenue:1." + token,
                                      "subject": "revenue · PPCC buyer awards",
                                      "received_at": "2026-12-30T00:00:00Z"}]
                return len(ingest(db, snapshot)[1]["items"])

            self.assertEqual(poll([first]), 1)
            self.assertEqual(poll([first, second]), 2)
            self.assertEqual(poll([second, first]), 2)
            self.assertEqual(poll([changed, second]), 3)
            self.assertEqual(poll([]), 4)
            with self.assertRaises(ValueError):
                poll([dict(first, tender_id="2")])
            with self.assertRaises(ValueError):
                poll([first], "1006")
            self.assertEqual(poll([first]), 5)

    def test_query_binding_and_changes(self):
        query = "buyer:1005?category=goods"
        binding = hashlib.sha256(f"lr|{query}".encode()).hexdigest()
        snapshot = {"schema": 1, "country": "lr", "organization": "office", "environment": "prod",
                    "case_binding": ("revenue", binding)}
        first = {"1": None}
        second = {"1": "2026-12-02T12:00:00Z", "2": None}
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "watch.sqlite"
            for rows, count in [(first, 1), (first, 1), (second, 2), (first, 3), ({}, 4)]:
                token = liberia_buyer_key({"query": query, "deadlines": rows})
                snapshot["items"] = [{"id": "ppcc-buyer:revenue:1." + token,
                                      "subject": "revenue · PPCC buyer tenders",
                                      "received_at": "2026-12-30T00:00:00Z"}]
                _, feed = ingest(db, snapshot)
                self.assertEqual(len(feed["items"]), count)
            token = liberia_buyer_key({"query": "buyer:1005", "deadlines": {}})
            snapshot["items"][0]["id"] = "ppcc-buyer:revenue:1." + token
            with self.assertRaises(ValueError):
                ingest(db, snapshot)
