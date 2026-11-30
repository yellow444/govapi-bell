import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import MALDIVES_APPEALS, SRI_LANKA_RTI_ORDER, status_code


class SouthAsiaObservations(unittest.TestCase):
    def capture(self, country, alias, status, binding):
        with patch("bell.HTTPConnection") as connector:
            response = connector.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps({"country": country, "environment": "prod",
                                                     "code": status_code(status), "binding": binding}).encode()
            result = provider_snapshot(country, alias, "local-team", "prod", 1234)
            self.assertIn("watch=1", connector.return_value.request.call_args.args[1])
            return result

    def test_list_memberships_stay_separate_and_rebinding_fails(self):
        with TemporaryDirectory() as folder:
            db = Path(folder) / "mv.db"
            completed = self.capture("mv", "complete-list", MALDIVES_APPEALS["completed"], "a" * 64)
            ongoing = self.capture("mv", "ongoing-list", MALDIVES_APPEALS["ongoing"], "b" * 64)
            self.assertEqual(ingest(db, completed)[0], 1)
            self.assertEqual(ingest(db, ongoing)[0], 1)
            self.assertEqual(ingest(db, completed)[0], 0)
            with self.assertRaises(ValueError):
                ingest(db, self.capture("mv", "complete-list", MALDIVES_APPEALS["ongoing"], "b" * 64))
            items = read_archive(db, 10)["items"]
            self.assertEqual(len(items), 2)
            self.assertEqual({item["subject"] for item in items}, {completed["items"][0]["subject"], ongoing["items"][0]["subject"]})

    def test_repeat_of_one_order_keeps_first_observed_time(self):
        with TemporaryDirectory() as folder:
            db = Path(folder) / "lk.db"
            initial = self.capture("lk", "my-appeal", SRI_LANKA_RTI_ORDER, "c" * 64)
            ingest(db, initial)
            self.assertEqual(ingest(db, self.capture("lk", "my-appeal", SRI_LANKA_RTI_ORDER, "c" * 64))[0], 0)
            self.assertEqual(read_archive(db, 10)["items"], initial["items"])
