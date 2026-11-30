from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import KH_ISSUED, KH_SAMPLE, KH_SOURCE, KH_URL, status_code


class CdcObservationTests(TestCase):
    def snapshot(self, state, binding="a" * 64, alias="my-certificate", environment="prod"):
        body = {"country": "kh", "environment": "prod", "binding": binding,
                "code": status_code(state)}
        with patch("bell.HTTPConnection") as connector:
            response = connector.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(body).encode()
            return provider_snapshot("kh", alias, "one-office", environment, 8765)

    def test_sample_and_issued_observations_keep_their_own_binding_and_time(self):
        for state in (KH_SAMPLE, KH_ISSUED):
            with self.subTest(state=state), TemporaryDirectory() as folder:
                db = Path(folder) / "observations.sqlite"
                count, feed = ingest(db, self.snapshot(state))
                self.assertEqual(count, 1)
                self.assertEqual((feed["source"], feed["source_url"]), (KH_SOURCE, KH_URL))
                item, = feed["items"]
                self.assertEqual(item["subject"], "my-certificate · " + state)
                self.assertEqual(datetime.fromisoformat(item["received_at"]).utcoffset(), timedelta())
                self.assertEqual(ingest(db, self.snapshot(state)), (0, feed))
                for other in (self.snapshot(state, binding="b" * 64), self.snapshot(state, alias="other")):
                    with self.assertRaises(ValueError):
                        ingest(db, other)
                self.assertEqual(read_archive(db, 10), feed)

    def test_unsupported_states_and_test_environment_fail(self):
        with self.assertRaises(ValueError):
            self.snapshot("application-approved")
        with self.assertRaises(ValueError):
            self.snapshot(KH_SAMPLE, environment="test")
