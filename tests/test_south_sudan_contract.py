from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bell import ingest, read_archive
from public_case_watch import ss_event


class ContractTests(unittest.TestCase):
    def test_registration_changes(self):
        baseline = "registration|PPDAA/LC1-001|Active|Example|LC1|10,000 USD equivalent|2027-11-24"
        item = {"received_at": "2026-10-01T00:00:00+00:00"}
        digest = sha256(b"ss|PPDAA/LC1-001").hexdigest()
        snapshot = {"schema": 1, "country": "ss", "environment": "prod", "organization": "office",
                    "case_binding": ("supplier", digest), "items": [item]}
        with TemporaryDirectory() as directory:
            db = Path(directory) / "watch.sqlite"
            for value in (baseline, baseline.replace("|LC1|", "|LC2|"),
                          baseline.replace("10,000", "20,000").replace("|LC1|", "|LC2|"),
                          baseline.replace("2027", "2028").replace("10,000", "20,000").replace("|LC1|", "|LC2|"),
                          baseline.replace("Active", "Suspended"),
                          "registration|PPDAA/LC1-001|Unlisted||||", baseline):
                item["id"] = f"ppdaa:supplier:1.{value}"
                item["subject"] = "supplier · " + value.split("|")[2]
                self.assertEqual(ingest(db, snapshot)[0], 1)
                self.assertEqual(ingest(db, snapshot)[0], 0)
            item["id"] = item["id"].replace("LC1-001", "LC1-002")
            with self.assertRaises(ValueError):
                ingest(db, snapshot)

    def test_changes_reversion_and_failed_check(self):
        baseline = "Awarded|100.00|USD|Example Ltd|2026-09-28|2026-09-15"
        item = {"received_at": "2026-10-01T00:00:00+00:00"}
        snapshot = {"schema": 1, "country": "ss", "environment": "prod", "organization": "office",
                    "case_binding": ("contract", "a" * 64), "items": [item]}
        with TemporaryDirectory() as directory:
            db = Path(directory) / "watch.sqlite"
            for value, expected in ((baseline, 1), (baseline, 0), (baseline.replace("100", "200"), 1),
                                    (baseline.replace("USD", "SSP"), 1),
                                    (baseline.replace("Example Ltd", "Other Ltd"), 1),
                                    (baseline.replace("09-28", "09-29"), 1),
                                    (baseline.replace("09-15", "09-16"), 1),
                                    (baseline.replace("Awarded", "Cancelled"), 1), (baseline, 1)):
                item["id"] = f"ppdaa:contract:1.{value}"
                item["subject"] = "contract · " + value.split("|")[0]
                self.assertEqual(ingest(db, snapshot)[0], expected)
            item["id"] = "ppdaa:contract:1." + baseline[:-1]
            with self.assertRaises(ValueError):
                ingest(db, snapshot)
            items = read_archive(db, 10)["items"]
            self.assertEqual(sorted(ss_event(row["id"].split(":")[-1])["sequence"] for row in items),
                             list(range(1, 9)))
