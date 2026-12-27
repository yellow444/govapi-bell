from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bell import ingest, read_archive
from public_case_watch import MZ_STATE, mz_event, mz_snapshot


class InticTests(unittest.TestCase):
    def test_changes_and_reversion(self):
        item = {"received_at": "2026-12-26T00:00:00+00:00", "subject": f"cloud · {MZ_STATE}"}
        snapshot = {"schema": 1, "country": "mz", "environment": "prod", "organization": "office",
                    "case_binding": ("cloud", "a" * 64), "items": [item]}
        first = [{"category": "Avançada", "location": None}]
        later = [{"category": "Avançada", "location": "Beira"}, {"category": "Avançada", "location": "Maputo"}]
        changed = [later[0], {"category": "Other", "location": "Maputo"}]
        with TemporaryDirectory() as directory:
            db = Path(directory) / "watch.sqlite"
            for edition, rows, expected in (("2026-09", first, 1), ("2026-10", first, 0),
                                            ("2026-12", later, 1), ("2026-12", later, 0),
                                            ("2026-12", changed, 1), ("2026-12", later, 1)):
                item["id"] = "intic:cloud:1." + mz_snapshot(edition, rows)
                self.assertEqual(ingest(db, snapshot)[0], expected)
            snapshot["case_binding"] = ("cloud", "b" * 64)
            with self.assertRaises(ValueError):
                ingest(db, snapshot)
            items = read_archive(db, 10)["items"]
            events = sorted((mz_event(row["id"].split(":")[-1]) for row in items), key=lambda e: e["sequence"])
            self.assertEqual([e["licence_rows"] for e in events], [first, later, changed, later])

    def test_rejects_ambiguous_rows(self):
        row = {"category": "Avançada", "location": "Maputo"}
        for rows in ([], [row, row], [row, {"category": "A", "location": None}],
                     [dict(row, category="")], [dict(row, location="")]):
            with self.assertRaises(ValueError):
                mz_snapshot("2026-12", rows)
        with self.assertRaises(ValueError):
            mz_event("1.invalid")
