import hashlib
from pathlib import Path
import tempfile
import unittest

from bell import ingest
from public_case_watch import liberia_awards_key, liberia_tender_event, liberia_terms_key


class LiberiaTenderTests(unittest.TestCase):
    def test_items_by_id_and_missing_deadline(self):
        item = {"id": "N7710", "description": "Vehicles", "classification":
                {"id": "N7710", "scheme": "ISIC", "description": "Rental", "uri": "https://example.org/isic"}}
        terms = {"value": None, "enquiry_period": None, "number_of_tenderers": 0, "tenderers": None,
                 "buyer": None, "procurement_method": None, "procurement_method_details": None,
                 "has_enquiries": False, "award_period": None, "description": "Rental",
                 "main_procurement_category": "services", "submission_method": ["written"],
                 "eligibility_criteria": None, "items": [item, {**item, "id": "N7720"}]}
        prefix = "264943|status not published||||" + liberia_awards_key([]) + "|"
        baseline = liberia_terms_key(terms)
        self.assertEqual(baseline, liberia_terms_key({**terms, "items": terms["items"][::-1]}))
        event = liberia_tender_event("1." + prefix + baseline)
        self.assertIsNone(event["deadline"])
        self.assertEqual(event["items"], terms["items"])
        self.assertNotIn("budget_matches_value", event)
        snapshot = {"schema": 1, "country": "lr", "organization": "office", "environment": "prod",
                    "case_binding": ("bid", hashlib.sha256(b"lr|264943").hexdigest())}
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "watch.sqlite"
            extended = {**terms, "project_id": None, "budget": None}
            for record in (terms, extended, extended):
                snapshot["items"] = [{"id": "ppcc-tender:bid:1." + prefix + liberia_terms_key(record),
                                      "subject": "bid · status not published", "received_at": "2026-12-26T00:00:00Z"}]
                _, feed = ingest(db, snapshot)
            self.assertEqual(len(feed["items"]), 2)
            snapshot["items"][0]["id"] = "ppcc-tender:bid:1." + prefix + baseline
            with self.assertRaises(ValueError):
                ingest(db, snapshot)
        for items in ([], [item], [{**item, "description": "New"}]):
            self.assertNotEqual(baseline, liberia_terms_key({**terms, "items": items}))
        with self.assertRaises(ValueError):
            liberia_terms_key({**terms, "items": [item, item]})

    def test_tender_terms_history(self):
        snapshot = {"schema": 1, "country": "lr", "organization": "office", "environment": "prod",
                    "case_binding": ("bid", hashlib.sha256(b"lr|49327").hexdigest())}
        legacy = "49327|complete|2026-01-30T14_00_00Z|||" + liberia_awards_key([])
        terms = {"value": {"amount": 574840, "currency": "USD"}, "number_of_tenderers": 0,
                 "enquiry_period": {"startDate": "2026-01-19T12:36:35Z", "endDate": "2026-01-29T16:00:00Z"},
                 "tenderers": None}
        participants = [{"id": "1", "name": "A"}, {"id": "2", "name": "B"}]
        joined = {**terms, "number_of_tenderers": 2, "tenderers": participants}
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "watch.sqlite"
            details = {**terms, "buyer": {"id": "1674", "name": "Ministry"},
                       "procurement_method": "open", "procurement_method_details": "Open bidding",
                       "has_enquiries": False, "award_period": {"startDate": "2026-02-02T14:10:00Z"}}
            for row in (None, terms, terms, {**terms, "tenderers": []}, joined,
                        {**joined, "tenderers": participants[::-1]},
                        {**joined, "value": {"amount": 574841, "currency": "USD"}},
                        {**joined, "enquiry_period": {**terms["enquiry_period"], "endDate": "2026-01-30T16:00:00Z"}},
                        terms, details, details, {**details, "has_enquiries": True}, details):
                value = legacy if row is None else legacy + "|" + liberia_terms_key(row)
                snapshot["items"] = [{"id": "ppcc-tender:bid:1." + value, "subject": "bid · complete",
                                      "received_at": "2026-08-26T00:00:00+00:00"}]
                _, feed = ingest(db, snapshot)
            events = [liberia_tender_event(item["id"].split(":")[-1]) for item in feed["items"]]
            events.sort(key=lambda event: event["sequence"])
            self.assertEqual([event["number_of_tenderers"] for event in events], [None, 0, 0, 2, 2, 2, 0, 0, 0, 0])
            self.assertNotIn("buyer", events[6])
            self.assertEqual([event["has_enquiries"] for event in events[7:]], [False, True, False])
            snapshot["items"][0]["id"] = "ppcc-tender:bid:1." + legacy + "|" + liberia_terms_key(terms)
            with self.assertRaises(ValueError):
                ingest(db, snapshot)
            self.assertIsNone(events[1]["tenderers"])
            self.assertEqual(events[2]["tenderers"], [])
            snapshot["items"][0]["id"] = "ppcc-tender:bid:1." + legacy
            with self.assertRaises(ValueError):
                ingest(db, snapshot)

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
