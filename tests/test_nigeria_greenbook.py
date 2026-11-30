import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import GREENBOOK_ACTIVE, GREENBOOK_SOURCE, status_code


class NigeriaRegistrationObservationTests(unittest.TestCase):
    def test_repeated_decision_keeps_first_observation_and_source(self):
        observation_code = status_code(GREENBOOK_ACTIVE)
        with patch("bell.HTTPConnection") as connect:
            response = connect.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps({"country": "ng", "environment": "prod",
                                                     "code": observation_code, "binding": "a" * 64}).encode()
            observation = provider_snapshot("ng", "my-registration", "local-team", "prod", 8765)
        with TemporaryDirectory() as directory:
            database = Path(directory) / "archive.sqlite"
            added, first = ingest(database, observation)
            self.assertEqual(added, 1)
            self.assertEqual(first["source"], GREENBOOK_SOURCE)
            self.assertEqual(first["case_binding"], ["my-registration", "a" * 64])
            self.assertEqual(len(first["items"]), 1)
            self.assertEqual(ingest(database, observation), (0, first))
            for change in ({"case_binding": ("my-registration", "b" * 64)}, {"organization": "other-team"}):
                with self.assertRaises(ValueError):
                    ingest(database, {**observation, **change})
            self.assertEqual(read_archive(database, 5), first)
