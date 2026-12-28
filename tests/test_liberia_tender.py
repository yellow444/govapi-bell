import hashlib
from pathlib import Path
import tempfile
import unittest

from bell import ingest
from public_case_watch import liberia_awards_key, liberia_tender_event


class LiberiaTenderTests(unittest.TestCase):
    def test_award_history_and_legacy_upgrade(self):
        snapshot = {"schema": 1, "country": "lr", "organization": "office", "environment": "prod",
                    "case_binding": ("bid", hashlib.sha256(b"lr|49327").hexdigest())}
        legacy = "49327|complete|2026-01-30T14_00_00Z||"
        award = {"id": "1670", "status": "active", "date": "2026-08-25T15:12:59Z",
                 "suppliers": [{"id": "1195", "name": "Supplier"}],
                 "value": {"amount": 299999.72, "currency": "USD"}}
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "watch.sqlite"
            for rows in (None, [], [award], [award], [award, {**award, "id": "1669"}],
                         [{**award, "id": "1669"}, award], [award], []):
                value = legacy if rows is None else legacy + "|" + liberia_awards_key(rows)
                snapshot["items"] = [{"id": "ppcc-tender:bid:1." + value, "subject": "bid · complete",
                                      "received_at": "2026-08-26T00:00:00+00:00"}]
                _, feed = ingest(db, snapshot)
            events = [liberia_tender_event(item["id"].split(":")[-1]) for item in feed["items"]]
            events.sort(key=lambda event: event["sequence"])
            self.assertEqual([event["awards"] for event in events],
                             [None, [], [award], [{**award, "id": "1669"}, award], [award], []])
            snapshot["items"][0]["id"] = "ppcc-tender:bid:1." + legacy
            with self.assertRaises(ValueError):
                ingest(db, snapshot)

    def test_changes_and_reversion(self):
        binding = hashlib.sha256(b"lr|303292").hexdigest()
        snapshot = {"schema": 1, "country": "lr", "organization": "office", "environment": "prod",
                    "case_binding": ("bid", binding)}
        baseline = "303292|active|2026-12-01T14_00_00Z||1@" + "a" * 64
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "watch.sqlite"
            for value in (baseline, baseline, baseline.replace("active", "cancelled"),
                          baseline.replace("14_", "17_"), baseline.replace("||", "|303292 - 123@2026-11-30T14_00_00Z|"),
                          baseline.replace("a" * 64, "b" * 64), baseline):
                status = value.split("|")[1]
                snapshot["items"] = [{"id": "ppcc-tender:bid:1." + value, "subject": f"bid · {status}",
                                      "received_at": "2026-12-02T00:00:00+00:00"}]
                _, feed = ingest(db, snapshot)
            events = [liberia_tender_event(item["id"].split(":")[-1]) for item in feed["items"]]
            self.assertEqual(sorted(event["sequence"] for event in events), list(range(1, 7)))
            snapshot["items"][0]["id"] = "ppcc-tender:bid:1." + baseline.replace("303292", "303293")
            with self.assertRaises(ValueError):
                ingest(db, snapshot)
