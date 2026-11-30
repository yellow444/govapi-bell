import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive, read_snapshot
from public_case_watch import HELSINKI_SOURCE


class FinnishFeedbackTests(unittest.TestCase):
    def snapshot(self, env, response):
        with patch("bell.HTTPConnection") as connector:
            reader = connector.return_value.getresponse.return_value
            reader.status = 200
            reader.read.return_value = json.dumps(response).encode()
            snapshot = provider_snapshot("fi", "local-case", "local-team", env, 1234)
            path = connector.return_value.request.call_args.args[1]
            self.assertEqual("watch=" in path, env == "prod")
            return snapshot

    def test_separate_scopes_and_clock(self):
        stamp = "2025-01-01T00:00:00Z"
        qa = self.snapshot("test", {"kind": "outbound message event",
                                    "events": [{"type": "Receipt confirmed", "timestamp": stamp}]})
        public = self.snapshot("prod", {"country": "fi", "environment": "prod",
                                        "binding": "a" * 64, "code": "processing"})
        self.assertEqual(qa["items"][0]["received_at"], "2025-01-01T00:00:00+00:00")
        with tempfile.TemporaryDirectory() as local:
            path = Path(local) / "public.sqlite"
            self.assertEqual(ingest(path, public)[0], 1)
            self.assertEqual(ingest(path, public)[0], 0)
            self.assertEqual(read_archive(path, 10)["source"], HELSINKI_SOURCE)
            with self.assertRaises(ValueError):
                ingest(path, qa)
            with self.assertRaises(ValueError):
                ingest(path, dict(public, case_binding=("local-case", "b" * 64)))
            file = Path(local) / "snapshot.json"
            file.write_text(json.dumps(qa), encoding="utf-8")
            self.assertEqual(read_snapshot(file), qa)
            for env in ("prod", "test"):
                file.write_text(json.dumps(dict(public, environment=env)), encoding="utf-8")
                with self.assertRaises(ValueError):
                    read_snapshot(file)

    def test_city_record_cannot_become_a_qa_event(self):
        with self.assertRaises(ValueError):
            self.snapshot("test", {"kind": "Helsinki public feedback", "state": "READY", "events": []})
