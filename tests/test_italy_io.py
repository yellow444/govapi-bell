import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive, read_snapshot


class AppIoArchiveTests(unittest.TestCase):
    def test_one_provider_creation_pinned_to_its_message(self):
        data = {"kind": "App IO sandbox message", "environment": "test", "binding": "f" * 64,
                "events": [{"type": "Sandbox message created", "timestamp": "2025-02-03T04:05:06Z"}]}
        with patch("bell.HTTPConnection") as connect:
            response = connect.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(data).encode()
            snapshot = provider_snapshot("it", "my-io-test", "test-office", "test", 1234)
            self.assertIn("watch=1", connect.return_value.request.call_args.args[1])
            for alias, environment in (("other", "test"), ("my-io-test", "prod")):
                with self.assertRaises(ValueError):
                    provider_snapshot("it", alias, "test-office", environment, 1234)
            response.read.return_value = json.dumps({**data, "events": [{"type": "Message read", "timestamp": "2025-01-01T00:00:00Z"}]}).encode()
            with self.assertRaises(ValueError):
                provider_snapshot("it", "my-io-test", "test-office", "test", 1234)
        with TemporaryDirectory() as local:
            db = Path(local) / "archive.sqlite"
            count, first = ingest(db, snapshot)
            self.assertEqual(count, 1)
            self.assertEqual(ingest(db, snapshot), (0, first))
            self.assertEqual(read_archive(db, 1), first)
            with self.assertRaises(ValueError):
                ingest(db, {**snapshot, "case_binding": ("my-io-test", "b" * 64)})
            with self.assertRaises(ValueError):
                ingest(db, {**snapshot, "items": [{**snapshot["items"][0], "id": "another-creation"}]})
            with self.assertRaises(ValueError):
                ingest(db, {**snapshot, "organization": "other-office"})
            local_input = Path(local) / "snapshot.json"
            local_input.write_text(json.dumps(first))
            with self.assertRaises(ValueError):
                read_snapshot(local_input)
