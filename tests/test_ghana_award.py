import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import GHANA_AWARD, GHANA_SOURCE, status_code


class GhanaAwardObservationTests(unittest.TestCase):
    def test_preserves_first_observation_and_rejects_other_supplier_or_organization(self):
        with patch("bell.HTTPConnection") as connect:
            response = connect.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps({"country": "gh", "environment": "prod",
                "code": status_code(GHANA_AWARD), "binding": "a" * 64}).encode()
            observation = provider_snapshot("gh", "my-award", "local-team", "prod", 8765)
        with TemporaryDirectory() as directory:
            db = Path(directory, "archive.sqlite")
            added, first = ingest(db, observation)
            self.assertEqual(added, 1)
            self.assertEqual(first["source"], GHANA_SOURCE)
            self.assertEqual(first["case_binding"], ["my-award", "a" * 64])
            self.assertEqual(len(first["items"]), 1)
            self.assertEqual(ingest(db, observation), (0, first))
            for change in ({"case_binding": ("my-award", "b" * 64)}, {"organization": "another-office"}):
                with self.assertRaises(ValueError):
                    ingest(db, {**observation, **change})
            self.assertEqual(read_archive(db, 5), first)
