from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bell import ingest, read_archive
from public_case_watch import BA_STATES, ba_event


class BosniaProcurementTests(unittest.TestCase):
    def test_changes_and_reversions(self):
        for kind in ("award", "termination", "contract"):
            details = "47866.2053311.246" if kind == "contract" else "1-2-3-4/26.123"
            original = f"{kind}.27.20261222T2300000000000Z.20261225T1433048642124Z.{details}"
            changed = original.replace("8642124Z", "8642125Z")
            revised = changed.replace(details, "47866.2053311.247" if kind == "contract" else "1-2-3-4/26.124")
            item = {"received_at": "2026-12-26T00:00:00+00:00", "subject": "record · " + BA_STATES[kind]}
            snapshot = {"schema": 1, "country": "ba", "environment": "prod", "organization": "office",
                        "case_binding": ("record", "a" * 64), "items": [item]}
            with self.subTest(kind=kind), TemporaryDirectory() as directory:
                db = Path(directory) / "watch.sqlite"
                for value, expected in ((original, 1), (original, 0), (changed, 1), (revised, 1), (original, 1)):
                    item["id"] = f"ejn:record:1.{value}"
                    self.assertEqual(ingest(db, snapshot)[0], expected)
                for bad in (original.replace(".27.", ".28."), original.replace("8642124Z", "864212Z")):
                    item["id"] = f"ejn:record:1.{bad}"
                    with self.assertRaises(ValueError):
                        ingest(db, snapshot)
                feed = read_archive(db, 10)
                self.assertEqual(feed["case_binding"], ["record", "a" * 64])
                self.assertEqual(sorted(ba_event(row["id"].split(":")[-1])["sequence"]
                                        for row in feed["items"]), [1, 2, 3, 4])

    def test_lot_changes(self):
        row = "8~1~Awarded~10_5~_~_~_~0~30192000-11"
        original = "lots.15.7~_~Awarded~10_5~_~_~_~0~_." + row
        item = {"received_at": "2026-12-26T00:00:00+00:00", "subject": "record · " + BA_STATES["lots"]}
        snapshot = {"schema": 1, "country": "ba", "environment": "prod", "organization": "office",
                    "case_binding": ("record", "a" * 64), "items": [item]}
        with TemporaryDirectory() as directory:
            db = Path(directory) / "watch.sqlite"
            for old, new in (("Awarded", "Terminated"), ("10_5", "11"), ("~0~", "~1~"),
                             ("30192000-11", "30192000-10"), ("30192000-11", "30199130-01"),
                             ("~_~_~_~", "~20261222T2300000000000Z~_~_~")):
                item["id"] = "ejn:record:1." + original.replace(row, row.replace(old, new))
                self.assertEqual(ingest(db, snapshot)[0], 1)
                self.assertEqual(ingest(db, snapshot)[0], 0)
                item["id"] = "ejn:record:1." + original
                self.assertEqual(ingest(db, snapshot)[0], 1)
            for bad in (original + "." + row, original.replace("~0~", "~2~"), original.replace(".15.", ".16.")):
                item["id"] = "ejn:record:1." + bad
                with self.assertRaises(ValueError):
                    ingest(db, snapshot)

    def test_lot_criteria_and_legacy_history(self):
        row = "8~1~Awarded~10_5~_~_~_~0~30192000-11"
        legacy = "lots.15." + row
        current = "lots.15.v2." + row + "~2-Price-Currency-80,11-Delivery-Day-20"
        item = {"received_at": "2026-12-26T00:00:00+00:00", "subject": "record · " + BA_STATES["lots"]}
        snapshot = {"schema": 1, "country": "ba", "environment": "prod", "organization": "office",
                    "case_binding": ("record", "a" * 64), "items": [item]}
        with TemporaryDirectory() as directory:
            db = Path(directory) / "watch.sqlite"
            for value in (legacy, current, current.replace("80", "79_5"), current.replace("Delivery", "Warranty"),
                          current.replace("Day", "Month"), current.split(",")[0], current, legacy):
                item["id"] = "ejn:record:1." + value
                self.assertEqual(ingest(db, snapshot)[0], 1)
                self.assertEqual(ingest(db, snapshot)[0], 0)
            for bad in (current.replace("11-Delivery", "2-Delivery"), current.replace("80", "101"),
                        current.replace("Day", "Unknown"), current + ".9~_~Awarded~10~_~_~_~0~_"):
                item["id"] = "ejn:record:1." + bad
                with self.assertRaises(ValueError):
                    ingest(db, snapshot)
            events = [ba_event(item["id"].split(":")[-1]) for item in read_archive(db, 10)["items"]]
            history = {event["sequence"]: event["lots"][0] for event in events}
            self.assertNotIn("criteria", history[1])
            self.assertEqual(history[2]["criteria"], [
                {"criterion_id": "2", "type": "Price", "value_unit_type": "Currency", "share": "80"},
                {"criterion_id": "11", "type": "Delivery", "value_unit_type": "Day", "share": "20"}])
            self.assertEqual(history[3]["criteria"][0]["share"], "79.5")
            self.assertFalse(history[2]["has_complaint"])
            self.assertEqual(history[2]["cpv_codes"], [{"code": "30192000-1", "is_main": True}])
            self.assertEqual(history[2]["estimated_value"], "10.5")

    def test_procedure_changes(self):
        stamp = "20261222T2300000000000Z"
        original = f"procedure.27.Announced.{stamp}.27.{stamp}.{stamp}"
        award = f".award.12.1-2-3/26.{stamp}.{stamp}"
        snapshot = {"schema": 1, "country": "ba", "environment": "prod", "organization": "office",
                    "case_binding": ("record", "a" * 64), "items": [
                        {"received_at": "2026-12-26T00:00:00+00:00", "subject": "record · " + BA_STATES["procedure"]}]}
        with TemporaryDirectory() as directory:
            db = Path(directory) / "watch.sqlite"
            changes = [original, original.replace("Announced", "Completed"),
                       original.replace(f".27.{stamp}.{stamp}", f".27._.{stamp}"),
                       original.rsplit(".", 1)[0] + "._", original + award,
                       original + award.replace("1-2-3", "1-2-4"), original]
            for value in changes:
                snapshot["items"][0]["id"] = f"ejn:record:1.{value}"
                self.assertEqual(ingest(db, snapshot)[0], 1)
                self.assertEqual(ingest(db, snapshot)[0], 0)
            for bad in (original + award + award, original.replace(".27.", ".28.")):
                snapshot["items"][0]["id"] = f"ejn:record:1.{bad}"
                with self.assertRaises(ValueError):
                    ingest(db, snapshot)
            self.assertEqual(len(read_archive(db, 10)["items"]), len(changes))
