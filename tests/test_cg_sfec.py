import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive


class SfecObservationTests(TestCase):
    def test_single_verified_certification_time_survives_restart(self):
        event = {"type": "Invoice fiscally certified", "timestamp": "2090-03-02T12:00:00+01:00"}
        reply = {"kind": "SFEC sandbox sales invoice", "environment": "test", "binding": "e" * 64, "events": [event]}
        with patch("bell.HTTPConnection") as http:
            response = http.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(reply).encode()
            snapshot = provider_snapshot("cg", "my-sfec-test", "test-office", "test", 8765)
            self.assertIn("watch=1", http.return_value.request.call_args.args[1])
            for change in ({"events": []}, {"events": [event, event]}, {"binding": None}, {"environment": "prod"}):
                response.read.return_value = json.dumps({**reply, **change}).encode()
                with self.assertRaises(ValueError):
                    provider_snapshot("cg", "my-sfec-test", "test-office", "test", 8765)
        with TemporaryDirectory() as tmp:
            db = Path(tmp) / "test.sqlite"
            added, initial = ingest(db, snapshot)
            self.assertEqual(added, 1)
            self.assertEqual(initial["items"][0]["received_at"], "2090-03-02T11:00:00+00:00")
            self.assertEqual(ingest(db, snapshot), (0, initial))
            for change in ({"organization": "another"}, {"case_binding": ("my-sfec-test", "a" * 64)},
                           {"items": [{**snapshot["items"][0], "id": "other-certificate-time"}]}):
                with self.assertRaises(ValueError):
                    ingest(db, {**snapshot, **change})
            self.assertEqual(read_archive(db, 1), initial)
