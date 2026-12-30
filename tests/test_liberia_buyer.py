import hashlib
from pathlib import Path
import tempfile
import unittest

from bell import ingest
from public_case_watch import liberia_buyer_key


class BuyerWatchTests(unittest.TestCase):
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
