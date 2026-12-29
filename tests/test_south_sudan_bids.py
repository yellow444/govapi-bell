from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bell import ingest, read_archive
from public_case_watch import ss_event


class TenderTests(unittest.TestCase):
    def test_procurement_changes_and_legacy_upgrade(self):
        base = "bid|Current|2027-01-12T0600|2027-01-12|" + "a" * 64
        details = "|details|Goods|Bidding|Women’s Project"
        item = {"received_at": "2026-12-28T00:00:00+00:00", "subject": "tender · Current"}
        snapshot = {"schema": 1, "country": "ss", "environment": "prod", "organization": "office",
                    "case_binding": ("tender", "b" * 64), "items": [item]}
        with TemporaryDirectory() as directory:
            db = Path(directory) / "watch.sqlite"
            for suffix in ("", details, details.replace("Goods", "Works"), details,
                           details.replace("Bidding", "Selection"), details,
                           details.replace("Project", "Agency"), details):
                item["id"] = "ppdaa:tender:1." + base + suffix
                self.assertEqual(ingest(db, snapshot)[0], 1)
                self.assertEqual(ingest(db, snapshot)[0], 0)
            for bad in ("", "|details|Goods|Bidding|", "|details|Goods|Bidding"):
                item["id"] = "ppdaa:tender:1." + base + bad
                with self.assertRaises(ValueError):
                    ingest(db, snapshot)
            events = [ss_event(row["id"].split(":")[-1]) for row in read_archive(db, 10)["items"]]
            self.assertEqual(len(events), 8)
            self.assertIsNone(min(events, key=lambda x: x["sequence"])["procuring_entity"])
            self.assertEqual(max(events, key=lambda x: x["sequence"])["procuring_entity"], "Women’s Project")

    def test_changes_and_failed_read(self):
        first = "bid|Current|2027-01-12T0600|2027-01-12|" + "a" * 64
        item = {"received_at": "2026-12-28T00:00:00+00:00"}
        snapshot = {"schema": 1, "country": "ss", "environment": "prod", "organization": "office",
                    "case_binding": ("tender", "b" * 64), "items": [item]}
        with TemporaryDirectory() as directory:
            db = Path(directory) / "watch.sqlite"
            for value, count in ((first, 1), (first, 0), (first.replace("Current", "Closed"), 1),
                                 (first.replace("0600", "0700"), 1),
                                 (first.replace("12|", "13|"), 1), (first[:-64] + "c" * 64, 1),
                                 (first, 1)):
                item["id"] = f"ppdaa:tender:1.{value}"
                item["subject"] = "tender · " + value.split("|")[1]
                self.assertEqual(ingest(db, snapshot)[0], count)
            item["id"] = "ppdaa:tender:1." + first[:-1]
            with self.assertRaises(ValueError):
                ingest(db, snapshot)
            items = read_archive(db, 10)["items"]
            self.assertEqual(sorted(ss_event(row["id"].split(":")[-1])["sequence"] for row in items),
                             list(range(1, 7)))

    def test_pdf_deadline_after_legacy_snapshot(self):
        base = "bid|Current|2027-01-12T0600|2027-01-12|" + "a" * 64
        item = {"received_at": "2026-12-28T00:00:00+00:00", "subject": "tender · Current"}
        snapshot = {"schema": 1, "country": "ss", "environment": "prod", "organization": "office",
                    "case_binding": ("tender", "b" * 64), "items": [item]}
        with TemporaryDirectory() as directory:
            db = Path(directory) / "watch.sqlite"
            for suffix, count in (("", 1), ("|2027-01-12T1700", 1), ("|2027-01-12T1700", 0),
                                  ("|2027-01-12T1800", 1), ("", 1)):
                item["id"] = "ppdaa:tender:1." + base + suffix
                self.assertEqual(ingest(db, snapshot)[0], count)
            for suffix in ("|", "|2027-01-12T2500", "|2027-01-12T1700|extra"):
                with self.assertRaises(ValueError):
                    ss_event("1." + base + suffix)
