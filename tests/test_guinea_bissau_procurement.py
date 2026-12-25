from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bell import ingest, read_archive
from public_case_watch import GW_STATES, gw_event


class ProcurementTests(unittest.TestCase):
    def test_baseline_changes_and_reversion(self):
        item = {"received_at": "2025-03-05T00:00:00+00:00"}
        snapshot = {"schema": 1, "country": "gw", "environment": "prod", "organization": "office",
                    "case_binding": ("tender", "a" * 64), "items": [item]}
        award = "award.1200.2025-03-01.2025-03-02." + "a" * 64
        contract = award.replace("award", "contract") + ".00999/DGCP/2025.2025-03-03.2025-03-04.1100"
        with TemporaryDirectory() as directory:
            db = Path(directory) / "watch.sqlite"
            for value, expected in ((award, 1), (award, 0), (contract, 1), (contract, 0),
                                    (contract.replace("1100", "1200"), 1), (award, 1)):
                item["id"] = f"dgcp:tender:1.{value}"
                item["subject"] = "tender · " + GW_STATES[value.split(".")[0]]
                self.assertEqual(ingest(db, snapshot)[0], expected)
            item["id"] = f"dgcp:tender:1.{contract[:-5]}"
            with self.assertRaises(ValueError):
                ingest(db, snapshot)
            items = read_archive(db, 10)["items"]
            self.assertEqual(sorted(gw_event(row["id"].split(":")[-1])["sequence"] for row in items),
                             [1, 2, 3, 4])
