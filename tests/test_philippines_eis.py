import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive


class EISArchiveTests(unittest.TestCase):
    def test_processing_terminal_repoll_and_cross_case(self):
        status = {"country":"ph", "environment":"test", "kind":"BIR EIS TEST invoice inquiry",
                  "binding":"c" * 64, "result_stage":"processing", "state":"EIS submission processing"}
        with TemporaryDirectory() as temp, patch("bell.HTTPConnection") as connect:
            db = Path(temp) / "archive.db"
            response = connect.return_value.getresponse.return_value
            response.status = 200
            def poll(country_env="test"):
                response.read.return_value = json.dumps(status).encode()
                return ingest(db, provider_snapshot("ph", "my-invoice", "test-office", country_env, 1234))

            self.assertEqual(poll()[0], 0)
            status.update(result_stage="verified", state="Invoice passed EIS TEST verification")
            count, first = poll()
            self.assertEqual(count, 1)
            self.assertEqual(poll(), (0, first))
            self.assertEqual(read_archive(db, 2)["items"], first["items"])
            self.assertEqual(first["case_binding"], ["my-invoice", status["binding"]])
            with self.assertRaises(ValueError):
                poll("prod")
            for changed in ({"binding":"b"*64}, {"result_stage":"failed","state":"Invoice failed EIS TEST verification"},
                            {"result_stage":"processing","state":"EIS submission processing"}):
                with self.subTest(changed=changed), patch.dict(status, changed), self.assertRaises(ValueError):
                    poll()
