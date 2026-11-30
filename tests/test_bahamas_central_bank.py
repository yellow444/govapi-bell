from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import unittest

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import BS_EDITION, BS_SOURCE, BS_STATES, status_code


class BahamasObservationTests(unittest.TestCase):
    def test_preserve_first_utc_observation_and_source_edition(self):
        with TemporaryDirectory() as tmp, patch("bell.HTTPConnection") as connection:
            db = Path(tmp) / "office.sqlite"
            response = connection.return_value.getresponse.return_value
            response.status = 200

            def poll(kind, day=BS_EDITION, digest="1"*64):
                response.read.return_value = json.dumps({"country": "bs", "environment": "prod", "binding": digest,
                    "code": status_code(BS_STATES[kind]), "register_as_of": day}).encode()
                return ingest(db, provider_snapshot("bs", "my-record", "office", "prod", 8765))

            added, first = poll("credit-union-in-liquidation")
            self.assertEqual((added, first["source"]), (1, BS_SOURCE))
            self.assertIn(BS_EDITION, first["items"][0]["id"])
            self.assertEqual(poll("credit-union-in-liquidation"), (0, first))
            for kind, day, digest in (("credit-union", BS_EDITION, "1"*64),
                                      ("credit-union-in-liquidation", "2099-12-31", "1"*64),
                                      ("credit-union-in-liquidation", BS_EDITION, "2"*64)):
                with self.assertRaises(ValueError):
                    poll(kind, day, digest)
            self.assertEqual(read_archive(db, 5), first)
