import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive


class CorrespondenceTest(unittest.TestCase):
    def test_pending_and_published_repeats_and_other_journal(self):
        alias = "my-tt02-message"
        result = {"kind": "Altinn TT02 correspondence", "environment": "test", "binding": "a" * 64, "events": []}
        with TemporaryDirectory() as temp, patch("bell.HTTPConnection") as connection:
            reply = connection.return_value.getresponse.return_value
            reply.status = 200
            def poll():
                reply.read.return_value = json.dumps(result).encode()
                return provider_snapshot("no", alias, "test-office", "test", 1234)

            db = Path(temp) / "bell.db"
            self.assertEqual(ingest(db, poll())[0], 0)
            result["events"] = [{"type": "Correspondence published", "timestamp": "2026-02-03T04:05:06Z"}]
            first = poll()
            self.assertEqual(ingest(db, first)[0], 1)
            self.assertEqual(ingest(db, poll())[0], 0)
            self.assertEqual(read_archive(db, 5)["items"][0]["received_at"], "2026-02-03T04:05:06+00:00")
            for alias_value, environment in ((alias, "prod"), ("other", "test")):
                with self.assertRaises(ValueError):
                    provider_snapshot("no", alias_value, "test-office", environment, 1234)
            for change in ({"items": []}, {"case_binding": (alias, "b" * 64)},
                           {"items": [{**first["items"][0], "id": "changed"}]}):
                with self.assertRaises(ValueError):
                    ingest(db, {**first, **change})
