import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import LS_ACK, LS_SPECIMEN, status_code


class LekukaReceiptObservation(TestCase):
    def snapshot(self, alias, environment, code, binding):
        body = {"country": "ls", "environment": environment, "environment_source": "operator-declared",
                "binding": binding, "code": code}
        with patch("bell.HTTPConnection") as connector:
            response = connector.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(body).encode()
            return provider_snapshot("ls", alias, "one-office", environment, 8765)

    def test_local_time_and_first_observation_are_independent(self):
        with TemporaryDirectory() as private:
            db = Path(private) / "one.sqlite"
            for environment, state in (("specimen", LS_SPECIMEN), ("test", LS_ACK), ("prod", LS_ACK)):
                store = db.with_suffix("." + environment)
                snapshot = self.snapshot("selected", environment, status_code(state), "a" * 64)
                added, feed = ingest(store, snapshot)
                self.assertEqual(added, 1)
                self.assertEqual(feed["items"][0]["subject"], "selected · " + state)
                self.assertEqual(ingest(store, self.snapshot("selected", environment, status_code(state), "a" * 64)), (0, feed))
                self.assertEqual(read_archive(store, 10), feed)
                for other in (self.snapshot("selected", environment, status_code(state), "b" * 64),
                              self.snapshot("other", environment, status_code(state), "a" * 64)):
                    with self.assertRaises(ValueError):
                        ingest(store, other)

    def test_specimen_result_cannot_create_test_or_production_observation(self):
        for env, state in (("prod", LS_SPECIMEN), ("test", LS_SPECIMEN), ("specimen", LS_ACK),
                           ("test", "Reproduced the receipt hash example")):
            with self.assertRaises(ValueError):
                self.snapshot("selected", env, status_code(state), "a" * 64)
