import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive, read_snapshot
from public_case_watch import BOTSWANA_APPROVAL, BOTSWANA_SOURCE, status_code


class BotswanaObservationTests(unittest.TestCase):
    def test_one_offline_file_observation_for_the_original_organization(self):
        status = {"country": "bw", "environment": "prod", "code": status_code(BOTSWANA_APPROVAL), "binding": "a" * 64}
        with patch("bell.HTTPConnection") as connector:
            response = connector.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(status).encode()
            observation = provider_snapshot("bw", "my-merger", "local-team", "prod", 8765)
            self.assertIn("watch=1", connector.return_value.request.call_args.args[1])
        with TemporaryDirectory() as directory:
            db = Path(directory) / "archive.db"
            added, first = ingest(db, observation)
            self.assertEqual(added, 1)
            self.assertEqual(first["source"], BOTSWANA_SOURCE)
            self.assertEqual(ingest(db, observation), (0, first))
            for changes in ({"case_binding": ("my-merger", "b" * 64)}, {"organization": "other-team"}):
                with self.assertRaises(ValueError):
                    ingest(db, {**observation, **changes})
            self.assertEqual(read_archive(db, 5), first)
            file = Path(directory) / "direct.json"
            file.write_text(json.dumps(first))
            with self.assertRaises(ValueError):
                read_snapshot(file)
