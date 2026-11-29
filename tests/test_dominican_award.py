"""Exercise a public-award match using only synthetic OCDS fields."""

from copy import deepcopy
import json
import unittest
from uuid import uuid4

from dominican_procurement_award import SOURCE, award_event


class DominicanAwardTests(unittest.TestCase):
    def setUp(self):
        self.original = {"ocid": "ocds-6550wx-" + uuid4().hex, "award_id": uuid4().hex,
                         "supplier_id": "DO-RPE-" + str(1).zfill(8)}
        self.award = {"id": self.original["award_id"], "status": "active", "date": "2020-03-08T08:30:00-04:00",
                      "suppliers": [{"id": self.original["supplier_id"], "name": "Private fixture text"},
                                    {"id": "DO-RPE-" + str(2).zfill(8)}]}
        self.release = {"ocid": self.original["ocid"], "tag": ["tender", "award"],
                        "date": "2020-05-09T00:00:00Z", "awards": [self.award, {"id": "other", "status": "cancelled"}]}
        self.package = {"uri": SOURCE, "version": "1.1", "releases": [self.release]}

    def match(self, package=None, expected=None, env="prod"):
        return award_event(json.dumps(self.package if package is None else package),
                           self.original if expected is None else expected, "my-award", env)

    def test_exact_award_date_and_no_source_ids(self):
        record = self.match()
        self.assertEqual("2020-03-08T12:30:00+00:00", record["received_at"])
        for value in (*self.original.values(), "Private fixture text"):
            self.assertNotIn(value, str(record))

    def test_rejects_wrong_award_supplier_status_or_ambiguous_rows(self):
        for field in self.original:
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.match(expected={**self.original, field: self.original[field] + "1"})
        bad = []
        for field, value in (("status", "cancelled"), ("status", "pending"), ("date", self.award["date"][:-6]),
                             ("suppliers", []), ("suppliers", [self.award["suppliers"][0]] * 2)):
            package = deepcopy(self.package)
            package["releases"][0]["awards"][0][field] = value
            bad.append(package)
        bad.append({**self.package, "releases": [self.release, self.release]})
        bad.append({**self.package, "releases": [{**self.release, "awards": [self.award, self.award]}]})
        bad.append({**self.package, "releases": [{**self.release, "tag": ["tender"]}]})
        for index, package in enumerate(bad):
            with self.subTest(index=index), self.assertRaises(ValueError):
                self.match(package)
        with self.assertRaises(ValueError):
            self.match(env="test")
