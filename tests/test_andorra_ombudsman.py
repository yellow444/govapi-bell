import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import AD_SOURCE, AD_STATES, AD_URL, status_code


class AndorraComplaint(TestCase):
    def snapshot(self, history, alias="my-complaint", binding="a" * 64, code=None):
        rows = [{"report_year": year, "status": AD_STATES[state]} for year, state in history]
        body = {"country": "ad", "environment": "prod", "binding": binding,
                "code": code or status_code(rows[-1]["status"]), "published_history": rows}
        with patch("bell.HTTPConnection") as connector:
            response = connector.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(body).encode()
            return provider_snapshot("ad", alias, "one-office", "prod", 8765)

    def test_realistic_annual_progression_is_idempotent(self):
        with TemporaryDirectory() as d:
            db = Path(d) / "one.sqlite"
            original = [(2022, "pending")]
            both = [*original, (2023, "complainant")]
            n, first = ingest(db, self.snapshot(original))
            self.assertEqual(n, 1)
            n, feed = ingest(db, self.snapshot(both))
            self.assertEqual(n, 1)
            self.assertIn(first["items"][0], feed["items"])
            self.assertEqual(ingest(db, self.snapshot(both)), (0, feed))
            self.assertEqual((feed["source"], feed["source_url"]), (AD_SOURCE, AD_URL))
            for different in (self.snapshot([(2023, "administration")]), self.snapshot(both, alias="other"),
                              self.snapshot(both, binding="b"*64)):
                with self.assertRaises(ValueError):
                    ingest(db, different)
            self.assertEqual(read_archive(db, 10), feed)

    def test_rejects_mixed_years_or_unmatched_outcome(self):
        for history in [[(2024, "pending")], [(2023, "pending"), (2022, "pending")],
                        [(2023, "complainant"), (2023, "administration")]]:
            with self.assertRaises(ValueError):
                self.snapshot(history)
        with self.assertRaises(ValueError):
            self.snapshot([(2022, "pending")], code=status_code(AD_STATES["complainant"]))
