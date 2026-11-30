import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import CCI_APPROVAL, CCI_SOURCE, status_code


class IndiaWatchTests(unittest.TestCase):
    def test_first_observation_of_one_combination(self):
        status = {"country": "in", "environment": "prod", "code": status_code(CCI_APPROVAL), "binding": "a" * 64}
        with patch("bell.HTTPConnection") as connector:
            response = connector.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(status).encode()
            observation = provider_snapshot("in", "my-merger", "local-team", "prod", 8765)
            self.assertIn("watch=1", connector.return_value.request.call_args.args[1])
        with TemporaryDirectory() as directory:
            db = Path(directory) / "archive.db"
            added, first = ingest(db, observation)
            self.assertEqual(added, 1)
            self.assertEqual(ingest(db, observation), (0, first))
            self.assertEqual(read_archive(db, 5), first)
            self.assertEqual(first["source"], CCI_SOURCE)
            self.assertEqual(len(first["items"]), 1)
            with self.assertRaisesRegex(ValueError, "different"):
                ingest(db, {**observation, "case_binding": ("my-merger", "b" * 64)})
