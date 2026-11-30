from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot
from public_case_watch import ONSSA_APPROVAL, ONSSA_SOURCE, ONSSA_SUSPENDED, status_code


class OnssaRegisterObservationTests(unittest.TestCase):
    def snapshot(self, state, binding):
        with patch("bell.HTTPConnection") as connect:
            response = connect.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps({"country": "ma", "environment": "prod",
                "binding": binding, "code": status_code(state)}).encode()
            return provider_snapshot("ma", "my-approval", "sample-office", "prod", 8765)

    def test_explicit_suspension_is_one_observation_of_that_edition(self):
        observation = self.snapshot(ONSSA_SUSPENDED, "a" * 64)
        with TemporaryDirectory() as directory:
            db = Path(directory, "observations.sqlite")
            added, first = ingest(db, observation)
            self.assertEqual(added, 1)
            self.assertEqual(first["items"][0]["subject"], "my-approval · " + ONSSA_SUSPENDED)
            self.assertEqual(first["source"], ONSSA_SOURCE)
            self.assertEqual(ingest(db, observation), (0, first))
            with self.assertRaises(ValueError):
                ingest(db, self.snapshot(ONSSA_APPROVAL, "b" * 64))
