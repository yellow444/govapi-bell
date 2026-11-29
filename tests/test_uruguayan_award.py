"""Exercise ARCE batch selection and publisher boundaries using synthetic data."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from uuid import uuid4

from procurement_award import ARCE_LICENSE, ARCE_PUBLISHER, ARCE_SOURCE, DGCP_SOURCE, award_event
from receipt_snapshot import local_text


class UruguayanAwardTests(unittest.TestCase):
    def setUp(self):
        self.original = {"ocid": "ocds-yfs5dr-" + uuid4().hex, "award_id": uuid4().hex,
                         "supplier_id": "R" + str(1).zfill(13)}
        award = {"id": self.original["award_id"], "status": "active", "date": "2024-01-13T00:00:00Z",
                 "suppliers": [{"name": "Fixture supplier", "id": self.original["supplier_id"]}]}
        other = {"id": uuid4().hex, "status": "cancelled", "suppliers": []}
        self.release = {"ocid": self.original["ocid"], "tag": ["award"], "date": "2024-02-01T00:00:00Z",
                        "awards": [other, award]}
        unrelated = {**self.release, "ocid": "ocds-yfs5dr-" + uuid4().hex}
        self.batch = {"version": "1.1", "uri": ARCE_SOURCE, "license": ARCE_LICENSE,
                      "publisher": {"name": ARCE_PUBLISHER}, "releases": [unrelated, self.release]}

    def read(self, package, country="uy"):
        return award_event(json.dumps(package), self.original, "my-award", "prod", country)

    def test_batch_records_the_matched_award_date(self):
        event = self.read(self.batch)
        self.assertEqual(event["received_at"], "2024-01-13T00:00:00+00:00")
        for value in (*self.original.values(), "Fixture supplier"):
            self.assertNotIn(value, str(event))

    def test_rejects_another_publisher_license_or_release(self):
        for change in ({"uri": DGCP_SOURCE}, {"publisher": {"name": "Other agency"}}, {"license": "different"},
                       {"releases": [self.release] * 2},
                       {"releases": [{**self.release, "tag": ["awardCancellation"]}]}):
            with self.subTest(change=list(change)), self.assertRaises(ValueError):
                self.read({**self.batch, **change})
        with self.assertRaises(ValueError):
            self.read(self.batch, country="do")
        changed = deepcopy(self.batch)
        changed["releases"][1]["awards"][1]["suppliers"][0]["id"] += "1"
        with self.assertRaises(ValueError):
            self.read(changed)

    def test_large_input_is_allowed_only_for_the_monthly_import(self):
        self.batch["padding"] = " " * (256 * 1024)
        script = Path(__file__).resolve().parents[1] / "receipt_snapshot.py"
        with tempfile.TemporaryDirectory() as folder:
            batch, mapping = Path(folder, "batch.json"), Path(folder, "mapping.json")
            config = {"country": "uy", "environment": "prod", "organization": "pilot-office",
                      "references": {"my-award": self.original}}
            batch.write_text(json.dumps(self.batch), encoding="utf-8")
            mapping.write_text(json.dumps(config), encoding="utf-8")
            args = [sys.executable, str(script), "--input", str(batch), "--config", str(mapping), "--reference", "my-award"]
            result = subprocess.run(args, capture_output=True, timeout=15)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(json.loads(result.stdout)["country"], "uy")
            with self.assertRaises(ValueError):
                local_text(batch)
