import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch, MagicMock

import bell


class SharedSandboxObservation(unittest.TestCase):
    def test_repeats_and_cross_case_changes(self):
        for code in ("vu", "ws"):
            original = {"binding": "a"*64, "source": "TaxCore shared vendor sandbox", "kind": "signed fiscal invoice",
                        "country": code, "environment": "test", "state": "Signed invoice returned", "sdc_time": "2099-02-01T01:02:03Z"}
            with self.subTest(code), TemporaryDirectory() as folder, patch.object(bell,"HTTPConnection") as net:
                response = MagicMock(status=200)
                net.return_value.getresponse.return_value = response
                db = Path(folder) / "bell.sqlite"
                def snapshot(**changed):
                    response.read.return_value = json.dumps({**original, **changed}).encode()
                    return bell.provider_snapshot(code, "test-pos", "office", "test", 8765)
                self.assertEqual(bell.ingest(db,snapshot())[0],1)
                self.assertEqual(bell.ingest(db,snapshot())[0],0)
                entry = bell.read_archive(db,1)["items"][0]
                self.assertIn(original["sdc_time"],entry["subject"])
                self.assertNotEqual(entry["received_at"],original["sdc_time"])
                for changed in ({"binding":"b"*64},{"sdc_time":"2099-02-02T01:02:03Z"},{"sdc_time":"invalid"},{"environment":"prod"}):
                    with self.assertRaises(ValueError):
                        bell.ingest(db,snapshot(**changed))
