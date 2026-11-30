import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import QA_SOURCE, QA_URL


class QatarWipoArchive(TestCase):
    def snapshot(self, code, alias="my-domain", organization="one-office", **fields):
        body = {"country": "qa", "environment": "prod", "binding": "a" * 64, "code": code, **fields}
        with patch("bell.HTTPConnection") as connector:
            response = connector.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(body).encode()
            return provider_snapshot("qa", alias, organization, "prod", 8765)

    def test_terminal_observation_is_unique_and_case_bound(self):
        with TemporaryDirectory() as d:
            db = Path(d) / "one.sqlite"
            snapshot = self.snapshot("transfer", decision_date="2025-02-01")
            added, feed = ingest(db, snapshot)
            self.assertEqual(added, 1)
            self.assertEqual(feed["items"][0]["id"], "wipo-qa:my-domain:transfer.2025-02-01")
            self.assertEqual((feed["source"], feed["source_url"]), (QA_SOURCE, QA_URL))
            self.assertEqual(ingest(db, self.snapshot("transfer", decision_date="2025-02-01")), (0, feed))
            for conflicting in (
                self.snapshot("transfer", decision_date="2025-02-02"),
                self.snapshot("transfer", decision_date="2025-02-01", organization="other-office"),
                self.snapshot("terminated"),
                self.snapshot("terminated", alias="different-case"),
                self.snapshot("terminated", binding="b" * 64),
            ):
                with self.assertRaises(ValueError):
                    ingest(db, conflicting)
            self.assertEqual(read_archive(db, 10), feed)

    def test_termination_preserves_absence_of_decision_date(self):
        result = self.snapshot("terminated")
        self.assertEqual(result["items"][0]["id"], "wipo-qa:my-domain:terminated")
        self.assertIn("Proceeding terminated", result["items"][0]["subject"])
        for code, fields in (
            ("terminated", {"decision_date": None}),
            ("transfer", {}),
            ("transfer", {"decision_date": "2025-02-31"}),
            ("pending", {}),
            ("terminated", {"environment": "test"}),
        ):
            with self.assertRaises(ValueError):
                self.snapshot(code, **fields)
