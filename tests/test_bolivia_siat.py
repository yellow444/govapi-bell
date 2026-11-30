import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive


class BoliviaObservationTest(TestCase):
    def observe(self, state, binding="a"*64):
        status = {"state": state, "environment": "test", "country": "bo", "binding": binding,
                  "kind": "SIAT PILOTO mass invoice batch"}
        with patch("bell.HTTPConnection") as connection:
            response = connection.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(status).encode()
            snapshot = provider_snapshot("bo", "local-batch", "office", "test", 8765)
            self.assertIn("watch=1", connection.return_value.request.call_args.args[1])
        return snapshot

    def test_repeat_bindings_and_independent_observation_times(self):
        with TemporaryDirectory() as root:
            db = Path(root)/"batch.db"
            first = self.observe("Batch validation pending")
            self.assertEqual(ingest(db, first)[0], 1)
            self.assertEqual(ingest(db, self.observe("Batch validation pending"))[0], 0)
            self.assertEqual(ingest(db, self.observe("Batch validated"))[0], 1)
            with self.assertRaises(ValueError):
                ingest(db, self.observe("Batch validation has observations", "b"*64))
            saved = read_archive(db, 10)
            self.assertEqual(saved["case_binding"], ["local-batch", "a"*64])
            self.assertEqual(len(saved["items"]), 2)
            self.assertIn(first["items"][0], saved["items"])
