import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bell import ingest, read_archive, read_snapshot
from receipt_snapshot import snapshot
from south_african_procurement_award import live_snapshot
from south_african_procurement_award import CODE, LABEL, LICENSE, POLICY, SOURCE, monthly_snapshot


class SouthAfricanAward(unittest.TestCase):
    def setUp(self):
        self.expected = {"ocid": "ocds-9t57fa-" + "0" * 12, "award_id": "0" * 12}
        self.config = {"country": "za", "organization": "purchasing-team", "environment": "prod",
                       "references": {"tracked": self.expected}}
        self.award = {"id": self.expected["award_id"], "status": "active"}
        self.release = {"tag": ["compiled"], "ocid": self.expected["ocid"], "awards": [self.award]}
        self.package = {"Version": "1.1", "Publisher": {"Name": "National Treasury (South Africa)", "Uri": SOURCE},
                        "PublicationPolicy": POLICY, "License": LICENSE, "Releases": [self.release]}

    def observe(self):
        return snapshot(self.config, "tracked", json.dumps(self.package))

    def test_live_supplier_changes(self):
        status = {"country": "za", "environment": "prod", "ocid": self.expected["ocid"],
                  "awards": [{"id": "1", "suppliers": [{"id": "3"}, {"id": "4"}]},
                             {"id": "2", "suppliers": [{"id": "5"}]}]}
        with TemporaryDirectory() as directory:
            db = Path(directory) / "live.db"
            def observe():
                return ingest(db, live_snapshot(status, "tracked", "purchasing-team"))[0]

            self.assertEqual(observe(), 2)
            status["awards"][0]["suppliers"].reverse()
            self.assertEqual(observe(), 0)
            omitted = status["awards"].pop()
            self.assertEqual(observe(), 0)
            status["awards"].append(omitted)
            self.assertEqual(observe(), 0)
            status["awards"][1]["suppliers"] = [{"id": "6"}]
            self.assertEqual(observe(), 1)
            status["awards"][1]["suppliers"] = [{"id": "5"}]
            self.assertEqual(observe(), 1)
            self.assertEqual(observe(), 0)
            archive = read_archive(db, 10)
            self.assertEqual(archive["ocid"], status["ocid"])
            self.assertEqual(len(archive["items"]), 4)
            with self.assertRaises(ValueError):
                ingest(db, self.observe())
            status["ocid"] = "ocds-9t57fa-7"
            with self.assertRaises(ValueError):
                observe()

    def test_monthly_observations(self):
        self.release["tender"] = {"id": "0" * 12}
        receipt = self.observe()
        self.package["Releases"].append(self.release)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "monthly.json"
            db = path.with_suffix(".db")

            def monthly():
                path.write_text(json.dumps(self.package), encoding="utf-8")
                return monthly_snapshot(path, "purchasing-team")

            added, feed = ingest(db, monthly())
            self.assertEqual(added, 2)
            self.assertEqual(ingest(db, monthly()), (0, feed))
            self.assertEqual(read_archive(db, 10), feed)
            with self.assertRaises(ValueError):
                ingest(db, receipt)
            other = path.with_suffix(".sqlite")
            ingest(other, receipt)
            with self.assertRaises(ValueError):
                ingest(other, monthly())
            self.release["awards"].append({"id": "1"})
            self.assertEqual(ingest(db, monthly())[0], 1)
            self.package["Releases"].append({**self.release, "tender": {"id": "9"}})
            with self.assertRaises(ValueError):
                monthly()
            self.assertEqual(len(read_archive(db, 10)["items"]), 3)

    def test_contract_history_in_existing_monthly_archive(self):
        self.release["tender"] = {"id": "0" * 12}
        self.package["Releases"].append(self.release)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "monthly.json"
            db = path.with_suffix(".db")

            def observe():
                path.write_text(json.dumps(self.package), encoding="utf-8")
                return ingest(db, monthly_snapshot(path, "purchasing-team"))[0]

            self.assertEqual(observe(), 2)
            contract = {"id": "5", "awardID": self.award["id"], "status": "active",
                        "value": {"amount": 1, "currency": "ZAR"}, "period": {"endDate": "2026-07-29T11:00:00Z"}}
            self.release["contracts"] = [contract, {**contract, "value": {"amount": 1.0, "currency": "ZAR"}}]
            self.assertEqual(observe(), 1)
            self.assertEqual(observe(), 0)
            self.release["contracts"] = [contract]
            for key, value in [("status", "cancelled"), ("value", {"amount": 2, "currency": "ZAR"}),
                               ("dateSigned", "2026-07-28T00:00:00Z"), ("period", {"endDate": "2026-08-01T00:00:00Z"}),
                               ("status", "active")]:
                contract[key] = value
                self.assertEqual(observe(), 1)
                self.assertEqual(observe(), 0)
            self.release["contracts"].append({**contract, "status": "cancelled"})
            with self.assertRaises(ValueError):
                observe()
            self.release["contracts"] = []
            self.assertEqual(observe(), 0)
            self.release["contracts"] = [contract]
            self.assertEqual(observe(), 0)
            items = read_archive(db, 20)["items"]
            self.assertEqual(len(items), 8)
            self.assertIn("changed status", items[0]["subject"])
            self.assertTrue(items[0]["id"].endswith(":5:6"))

    def test_first_observation_and_archive_binding(self):
        first = self.observe()
        self.assertEqual(first["items"][0]["subject"], f"tracked · {LABEL}")
        self.assertEqual(first["items"][0]["id"], f"receipt:tracked:{CODE}")
        with TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "snapshot.json"
            path.write_text(json.dumps(first), encoding="utf-8")
            _, original = ingest(root / "bell.db", read_snapshot(path))
            added, repeated = ingest(root / "bell.db", self.observe())
            self.assertEqual(added, 0)
            self.assertEqual(original, repeated)
            self.expected["award_id"] = self.award["id"] = "0" * 13
            with self.assertRaises(ValueError):
                ingest(root / "bell.db", self.observe())
            first["items"][0]["subject"] = "unapproved source text"
            path.write_text(json.dumps(first), encoding="utf-8")
            with self.assertRaises(ValueError):
                read_snapshot(path)

    def test_refuses_ambiguous_process_and_award(self):
        self.package["Releases"].append(self.release)
        with self.assertRaises(ValueError):
            self.observe()
        self.package["Releases"].pop()
        self.release["awards"].append(self.award)
        with self.assertRaises(ValueError):
            self.observe()

    def test_rejects_inactive_missing_wrong_source_or_environment(self):
        for key, value in (("status", "cancelled"), ("id", "missing")):
            with self.subTest(key=key):
                previous = self.award[key]
                self.award[key] = value
                with self.assertRaises(ValueError):
                    self.observe()
                self.award[key] = previous
        self.config["environment"] = "test"
        with self.assertRaises(ValueError):
            self.observe()
        self.config["environment"] = "prod"
        self.package["Publisher"]["Name"] = "Another publisher"
        with self.assertRaises(ValueError):
            self.observe()
