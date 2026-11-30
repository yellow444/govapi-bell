import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import KG_AWARD, status_code


class KyrgyzArchiveTests(unittest.TestCase):
    def test_keep_source_calendar_dates_when_offsets_cross_midnight(self):
        with TemporaryDirectory() as directory:
            db = Path(directory) / "archive.sqlite"
            observed = self.snapshot(award_date="2022-06-02", compiled_release_date="2022-06-01")
            added, archive = ingest(db, observed)
            self.assertEqual(added, 1)
            self.assertEqual(archive["items"][0]["id"], "kg-award:my-award:2022-06-02.2022-06-01")
            self.assertEqual(ingest(db, observed), (0, archive))
            with self.assertRaises(ValueError):
                ingest(db, self.snapshot(award_date="2022-06-01", compiled_release_date="2022-06-01"))

    def snapshot(self, **changes):
        status = {"country": "kg", "environment": "prod", "binding": "a" * 64, "code": status_code(KG_AWARD),
                  "award_date": "2018-01-03", "compiled_release_date": "2022-05-21", **changes}
        with patch("bell.HTTPConnection") as conn:
            reply = conn.return_value.getresponse.return_value
            reply.status = 200
            reply.read.return_value = json.dumps(status).encode()
            return provider_snapshot("kg", "my-award", "office", "prod", 8765)

    def test_one_immutable_observation(self):
        with TemporaryDirectory() as directory:
            db = Path(directory) / "archive.sqlite"
            added, first = ingest(db, self.snapshot())
            self.assertEqual(added, 1)
            self.assertEqual(ingest(db, self.snapshot()), (0, first))
            self.assertEqual(first, read_archive(db, 10))
            for changes in ({"binding": "b" * 64}, {"award_date": "2018-01-04"}, {"compiled_release_date": "2022-05-22"}):
                with self.subTest(), self.assertRaises(ValueError):
                    ingest(db, self.snapshot(**changes))
            self.assertEqual(first, read_archive(db, 10))
        for changes in ({"award_date": "2023-01-03"}, {"compiled_release_date": "2022-10-01"}):
            with self.subTest(), self.assertRaises(ValueError):
                self.snapshot(**changes)
