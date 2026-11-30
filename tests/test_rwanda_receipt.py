import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bell import RW_RECEIPT, ingest, provider_snapshot, read_archive


class RwandaBellTests(TestCase):
    def test_source_clock_is_separate_from_local_observation(self):
        status = {"country":"rw", "kind":"Rwanda VSDC normal-sale receipt", "environment":"test", "environment_source":"operator-declared", "state":RW_RECEIPT,
                  "receipt_issued_local":"2090-03-15T11:56:17", "binding":"a"*64}
        with patch("bell.HTTPConnection") as http:
            reply = http.return_value.getresponse.return_value
            reply.status = 200
            def snapshot(value):
                reply.read.return_value = json.dumps(value).encode()
                return provider_snapshot("rw","my-sale","local-office","test",8765)
            captured = snapshot(status)
            for change in ({"environment":"prod"},{"environment_source":"provider"},{"receipt_issued_local":"2090-03-15T11:56:17Z"}):
                with self.assertRaises(ValueError):
                    snapshot({**status, **change})
            with TemporaryDirectory() as d:
                db = Path(d)/"archive.sqlite"
                added, original = ingest(db,captured)
                self.assertEqual(added,1)
                self.assertEqual(ingest(db,snapshot(status)),(0,original))
                self.assertEqual(read_archive(db,1),original)
                self.assertEqual(original["environment_source"],"operator-declared")
                self.assertIn(status["receipt_issued_local"],original["items"][0]["subject"])
                self.assertTrue(original["items"][0]["received_at"].endswith("+00:00"))
                for change in ({"binding":"b"*64},{"receipt_issued_local":"2090-03-15T11:56:18"}):
                    with self.assertRaises(ValueError):
                        ingest(db,snapshot({**status,**change}))
