import json
import unittest

from zambian_procurement_award import LICENSE, POLICY, SOURCE, zambian_award_event


class ZambianAwardTest(unittest.TestCase):
    def setUp(self):
        self.expected = {"ocid": "ocds-23g63a01-000000", "award_id": "fictional-award",
                         "supplier_scheme": "test-register", "supplier_identifier": "fictional-supplier"}
        supplier = {"identifier": {"scheme": "test-register", "id": "fictional-supplier"}}
        self.award = {"id": "fictional-award", "suppliers": [supplier], "status": "active",
                      "date": "2020-01-02T03:04:05Z"}
        self.original = {"ocid": self.expected["ocid"], "tag": ["award"], "awards": [self.award]}
        self.compiled = {**self.original, "tag": ["compiled"],
                         "awards": [{**self.award, "date": "2020-01-02T03:04:06Z"}]}
        self.record = {"ocid": self.expected["ocid"], "compiledRelease": self.compiled,
                       "releases": [self.original]}
        self.package = {"uri": SOURCE + "2020/1", "license": LICENSE, "publicationPolicy": POLICY,
                        "publisher": {"name": "Zambia Public Procurement Authority"}, "records": [self.record]}

    def import_event(self):
        return zambian_award_event(json.dumps(self.package), self.expected, "my-award", "prod")

    def test_date_comes_from_explicit_award(self):
        self.assertEqual(self.import_event()["received_at"], "2020-01-02T03:04:05+00:00")

    def test_supplier_id_alone_does_not_identify_register(self):
        self.expected["supplier_scheme"] = "another-register"
        with self.assertRaises(ValueError):
            self.import_event()

    def test_tender_history_cannot_create_an_award(self):
        self.original["tag"] = ["tender"]
        with self.assertRaises(ValueError):
            self.import_event()

    def test_multiple_historical_award_decisions_require_disambiguation(self):
        self.record["releases"].append({**self.original, "tag": ["awardUpdate"]})
        with self.assertRaises(ValueError):
            self.import_event()

    def test_cancelled_compiled_award(self):
        self.compiled["awards"][0]["status"] = "cancelled"
        with self.assertRaises(ValueError):
            self.import_event()

    def test_other_source(self):
        self.package["uri"] = "https://example.invalid/2020/1"
        with self.assertRaises(ValueError):
            self.import_event()

    def test_ambiguous_supplier(self):
        self.award["suppliers"] *= 2
        with self.assertRaises(ValueError):
            self.import_event()
