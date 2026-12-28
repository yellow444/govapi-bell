from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from bell import ingest, read_archive
from public_case_watch import cnmp_event, cnmp_snapshot


class DjiboutiTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db = Path(directory.name) / "watch.sqlite"
        self.lots = [{"lot": i, "supplier": "STCD", "currency": "DJF", "amount": i * 100,
                      "award_date": "2026-09-30"} for i in (1, 2, 3)]

    def save(self, lots, status="Attribué", page="cnmp-test"):
        value = cnmp_snapshot("01928", page, status, lots)
        item = {"id": f"cnmp:purchase:1.{value}", "subject": f"purchase · {status}",
                "received_at": "2026-12-28T00:00:00+00:00"}
        return ingest(self.db, {"schema": 1, "country": "dj", "organization": "office",
                                "environment": "prod", "case_binding": ("purchase", "a" * 64),
                                "items": [item]})[0]

    def test_changes_and_reversions(self):
        self.assertEqual(self.save(self.lots), 1)
        self.assertEqual(self.save(self.lots[::-1]), 0)
        self.assertEqual(self.save(self.lots, "Annulé"), 1)
        self.assertEqual(self.save(self.lots), 1)
        for key, value in (("supplier", "MARILL"), ("amount", 999), ("award_date", "2026-10-01")):
            changed = [self.lots[0], {**self.lots[1], key: value}, self.lots[2]]
            self.assertEqual(self.save(changed), 1)
            self.assertEqual(self.save(changed), 0)
            self.assertEqual(self.save(self.lots), 1)
        events = [cnmp_event(item["id"].split(":")[-1]) for item in read_archive(self.db, 20)["items"]]
        self.assertEqual(sorted(e["sequence"] for e in events), list(range(1, 10)))

    def test_refuse_changed_identity(self):
        self.save(self.lots)
        for bad in (self.lots[:2], self.lots + [self.lots[0]], [{**self.lots[0], "lot": None}]):
            with self.assertRaises(ValueError):
                self.save(bad)
        with self.assertRaises(ValueError):
            self.save(self.lots, page="cnmp-other")
        self.assertEqual(len(read_archive(self.db, 10)["items"]), 1)
