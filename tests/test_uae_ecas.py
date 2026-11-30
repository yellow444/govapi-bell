import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive, read_snapshot
from public_case_watch import ECAS_ISSUED, ECAS_SOURCE, status_code


class EcasObservationTests(TestCase):
    def test_same_organization_certificate_and_observation_after_repeat(self):
        response = {"country": "ae", "environment": "prod", "code": status_code(ECAS_ISSUED), "binding": "a" * 64}
        with TemporaryDirectory() as tmp, patch("bell.HTTPConnection") as connection:
            db = Path(tmp) / "bell.db"
            reply = connection.return_value.getresponse.return_value
            reply.status = 200

            def poll(organization="office", alias="my-product"):
                reply.read.return_value = json.dumps(response).encode()
                return ingest(db, provider_snapshot("ae", alias, organization, "prod", 1234))

            added, first = poll()
            self.assertEqual(added, 1)
            self.assertEqual(first["source"], ECAS_SOURCE)
            self.assertEqual(poll(), (0, first))
            with self.assertRaises(ValueError):
                poll("other-organization")
            with self.assertRaises(ValueError):
                poll(alias="other-certificate")
            with patch.dict(response, {"binding": "b" * 64}), self.assertRaises(ValueError):
                poll()
            with patch.dict(response, {"code":"not-listed"}), self.assertRaises(ValueError):
                poll()
            self.assertEqual(read_archive(db, 25), first)
            capture = Path(tmp) / "capture.json"
            capture.write_text(json.dumps(first), encoding="utf-8")
            with self.assertRaises(ValueError):
                read_snapshot(capture)
