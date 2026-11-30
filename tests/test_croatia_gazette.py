import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import CROATIA_UPHELD, CROATIA_SOURCE, status_code


class CroatiaComplaintObservationTests(unittest.TestCase):
    def test_repeated_decision_keeps_first_observation_and_source(self):
        observation_code = status_code(CROATIA_UPHELD)
        with patch("bell.HTTPConnection") as connect:
            response = connect.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps({"country": "hr", "environment": "prod",
                                                     "code": observation_code, "binding": "a" * 64}).encode()
            observation = provider_snapshot("hr", "my-complaint", "local-team", "prod", 8765)
        with TemporaryDirectory() as directory:
            database = Path(directory) / "archive.sqlite"
            added, first = ingest(database, observation)
            self.assertEqual(added, 1)
            self.assertEqual(first["source"], CROATIA_SOURCE)
            self.assertEqual(len(first["items"]), 1)
            self.assertEqual(ingest(database, observation), (0, first))
            for change in ({"case_binding": ("my-complaint", "b" * 64)}, {"organization": "other-team"}):
                with self.assertRaises(ValueError):
                    ingest(database, {**observation, **change})
            self.assertEqual(read_archive(database, 5), first)
