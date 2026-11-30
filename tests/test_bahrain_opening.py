from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bell import ingest, read_archive
from public_case_watch import BAHRAIN_OPENED, BAHRAIN_SOURCE, status_code


class BahrainBellTests(unittest.TestCase):
    def test_one_organization_and_offer_per_export(self):
        alias = "my-offer"
        pair = (alias, "a" * 64)
        snapshot = {
            "schema": 1, "country": "bh", "environment": "prod", "organization": "my-office",
            "case_binding": pair,
            "items": [{"id": f"watch:{alias}:{status_code(BAHRAIN_OPENED)}", "subject": f"{alias} · {BAHRAIN_OPENED}",
                       "received_at": "2026-01-02T01:02:03+00:00"}],
        }
        with TemporaryDirectory() as tmp:
            db = Path(tmp) / "observed.db"
            count, archive = ingest(db, snapshot)
            self.assertEqual((count, archive["case_binding"], archive["source"]), (1, list(pair), BAHRAIN_SOURCE))
            self.assertEqual(ingest(db, snapshot), (0, archive))
            for change in ({"organization": "other-office"}, {"case_binding": (alias, "b" * 64)},
                           {"case_binding": ("other-offer", "b" * 64)}):
                with self.assertRaises(ValueError):
                    ingest(db, {**snapshot, **change})
            self.assertEqual(read_archive(db, 5), archive)
