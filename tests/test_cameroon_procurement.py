from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from bell import ingest, read_archive
from public_case_watch import cm_changes, cm_event


class ARMPTests(TestCase):
    def test_decisions_changes_and_incomplete_reads(self):
        award = "63946|37244~2026-10-01~Example Ltd~44921475"
        another = award + "|37245~2026-10-02~Example Ltd~44921475"
        item = {"received_at": "2026-10-03T00:00:00+00:00"}
        snapshot = {"schema": 1, "country": "cm", "environment": "prod", "organization": "office",
                    "case_binding": ("tender", "a" * 64), "items": [item]}

        def observe(value):
            item["id"] = f"armp:tender:1.{value}"
            item["subject"] = "tender · " + cm_event("1." + value)["status"]
            return ingest(db, snapshot)[0]

        with TemporaryDirectory() as directory:
            db = Path(directory) / "watch.sqlite"
            for value, expected in (("63946", 1), (award, 1), (award, 0), (another, 1),
                                    (another.replace("Example Ltd", "Other Ltd"), 1),
                                    (another.replace("44921475", "40000000"), 1), (another, 1)):
                self.assertEqual(observe(value), expected)
            for value in (award, another.replace("63946", "63947"), another.replace("37245", "37244")):
                with self.assertRaises(ValueError):
                    observe(value)
            items = read_archive(db, 10)["items"]
            history = sorted((cm_event(row["id"].split(":")[-1]) for row in items),
                             key=lambda event: event["sequence"])
            self.assertEqual([event["sequence"] for event in history], list(range(1, 7)))
            self.assertIn("new_decision", cm_changes(history[1], history[2])["37245"])
            self.assertIn("supplier", cm_changes(history[2], history[3])["37244"])
            self.assertIn("amount_fcfa", cm_changes(history[4], history[5])["37244"])
