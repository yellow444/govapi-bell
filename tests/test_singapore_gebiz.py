from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from bell import ingest, read_archive
from public_case_watch import GEBIZ_STATE, gebiz_event, gebiz_snapshot


class GeBIZTests(TestCase):
    def test_filter_history(self):
        with TemporaryDirectory() as directory:
            db = Path(directory) / "watch.sqlite"
            item = {"subject": "office · " + GEBIZ_STATE, "received_at": "2026-03-30T00:00:00+00:00"}
            snapshot = {"schema": 1, "country": "sg", "environment": "prod", "organization": "office",
                        "case_binding": ("office", "a" * 64), "items": [item]}
            first = ["Awarded", None, "Agency", "1", "Supplier", "Service", "T1", "1"]
            second = first[:-1] + ["2"]
            updated = second[:3] + ["2"] + second[4:]
            for rows, expected in (([first, second], 1), ([second, first], 0), ([first, updated], 1),
                                   ([first, updated, first[:6] + ["T2", "3"]], 1), ([first, second], 1)):
                item["id"] = "gebiz:office:1." + gebiz_snapshot(rows)
                self.assertEqual(ingest(db, snapshot)[0], expected)
            with self.assertRaises(ValueError):
                gebiz_snapshot([first, first])

    def test_observations_and_invoice_isolation(self):
        with TemporaryDirectory() as directory:
            db = Path(directory) / "watch.sqlite"
            item = {"subject": "tender · " + GEBIZ_STATE, "received_at": "2026-03-30T00:00:00+00:00"}
            snapshot = {"schema": 1, "country": "sg", "environment": "prod", "organization": "office",
                        "case_binding": ("tender", "a" * 64), "items": [item]}
            first = ["Awarded by Items", "30/3/2026"]
            second = ["Pending", None]
            rows = [first, second]
            for values, expected in ((rows, 1), (rows[::-1], 0), (rows + [first], 1),
                                     ([first, ["Pending", "1/4/2026"], first], 1),
                                     ([first, ["Awarded", "1/4/2026"], first], 1), (rows, 1)):
                item["id"] = "gebiz:tender:1." + gebiz_snapshot(values)
                self.assertEqual(ingest(db, snapshot)[0], expected)
            feed = read_archive(db, 10)
            self.assertEqual(feed["case_binding"], ["tender", "a" * 64])
            self.assertIn("GeBIZ", feed["source"])
            events = [gebiz_event(row["id"].split(":")[-1]) for row in feed["items"]]
            self.assertEqual(sorted(e["sequence"] for e in events), [1, 2, 3, 4, 5])
            self.assertEqual(sum(e["record_count"] for e in events), 13)
            invoice = {**snapshot, "items": [{**item, "id": "receipt:invoice:invoice-received",
                                              "subject": "invoice · Invoice received for validation"}]}
            del invoice["case_binding"]
            with self.assertRaises(ValueError):
                ingest(db, invoice)
            invoice_db = Path(directory) / "invoice.sqlite"
            ingest(invoice_db, invoice)
            self.assertNotIn("source", read_archive(invoice_db, 10))
            with self.assertRaises(ValueError):
                ingest(invoice_db, snapshot)

    def test_agency_and_amount_changes(self):
        with TemporaryDirectory() as directory:
            db = Path(directory) / "watch.sqlite"
            item = {"subject": "tender · " + GEBIZ_STATE, "received_at": "2026-03-30T00:00:00+00:00"}
            snapshot = {"schema": 1, "country": "sg", "environment": "prod", "organization": "office",
                        "case_binding": ("tender", "a" * 64), "items": [item]}
            pair = ["Awarded by Items", "21/6/2023"]
            legacy = [pair, pair]
            rows = [pair + ["Agency", "850000"], pair + ["Agency", "562500"]]
            for values, expected in ((legacy, 1), (rows, 1), (rows[::-1], 0),
                                     ([rows[0], pair + ["Agency", "0"]], 1),
                                     ([rows[0], pair + ["Other", "0"]], 1), (rows, 1)):
                item["id"] = "gebiz:tender:1." + gebiz_snapshot(values)
                self.assertEqual(ingest(db, snapshot)[0], expected)
            item["id"] = "gebiz:tender:1." + gebiz_snapshot(legacy)
            with self.assertRaises(ValueError):
                ingest(db, snapshot)
            events = [gebiz_event(row["id"].split(":")[-1]) for row in read_archive(db, 10)["items"]]
            events.sort(key=lambda event: event["sequence"])
            self.assertNotIn("agency", events[0]["results"][0])
            self.assertEqual([r["awarded_amt"] for r in events[1]["results"]], ["562500", "850000"])

    def test_supplier_and_description_changes(self):
        with TemporaryDirectory() as directory:
            db = Path(directory) / "watch.sqlite"
            item = {"subject": "tender · " + GEBIZ_STATE, "received_at": "2026-03-30T00:00:00+00:00"}
            snapshot = {"schema": 1, "country": "sg", "environment": "prod", "organization": "office",
                        "case_binding": ("tender", "a" * 64), "items": [item]}
            first = ["Awarded", "21/6/2023", "Agency", "850000", "A Ltd", "Service A"]
            second = ["Awarded", "21/6/2023", "Agency", "562500", "B Ltd", "Service B"]
            legacy = [first[:4], second[:4]]
            rows = [first, second]
            swapped = [first[:3] + [second[3]] + first[4:], second[:3] + [first[3]] + second[4:]]
            for values, expected in ((legacy, 1), (rows, 1), (rows[::-1], 0), (swapped, 1), (rows, 1),
                                     ([first, second[:4] + ["C Ltd", "Service B"]], 1),
                                     ([first, second[:4] + ["C Ltd", "Service C"]], 1),
                                     ([first, second[:4] + [None, None]], 1)):
                item["id"] = "gebiz:tender:1." + gebiz_snapshot(values)
                self.assertEqual(ingest(db, snapshot)[0], expected)
            item["id"] = "gebiz:tender:1." + gebiz_snapshot(legacy)
            with self.assertRaises(ValueError):
                ingest(db, snapshot)
            events = [gebiz_event(row["id"].split(":")[-1]) for row in read_archive(db, 10)["items"]]
            self.assertEqual(len(events), 7)
            self.assertEqual(max(e["sequence"] for e in events), 7)

    def test_invalid_results(self):
        for rows in ([], [["A", None]] * 101, [[True, None]], [["A", ""]],
                     [["A", None], ["A", None, "B", "1"]], [["A", None, "B", "NaN"]]):
            with self.assertRaises(ValueError):
                gebiz_snapshot(rows)
