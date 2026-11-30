import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import BJ_CONFIRMED, ingest, provider_snapshot, read_archive, read_snapshot


class EmecefConfirmationTests(unittest.TestCase):
    def test_only_one_local_first_observation_for_the_same_fiscal_receipt(self):
        for country, alias, kind, source in (
            ("bj", "my-emecef-test", "e-MECeF TEST sale", "DGI e-MECeF TEST · local invoice journal"),
            ("cd", "my-edef-test", "DGI RDC e-DEF TEST sale", "DGI RDC e-DEF TEST · local sale journal"),
        ):
            with self.subTest(country=country):
                self.check_archive(country, alias, kind, source)

    def check_archive(self, country, alias, kind, source):
        status = {"country": country, "kind": kind, "source": source, "environment": "test",
                  "state": BJ_CONFIRMED, "binding": "a" * 64}
        with TemporaryDirectory() as tmp, patch("bell.HTTPConnection") as connection:
            db = Path(tmp) / "bell.db"
            reply = connection.return_value.getresponse.return_value
            reply.status = 200

            def poll(organization="office", selected=alias, environment="test"):
                reply.read.return_value = json.dumps(status).encode()
                return ingest(db, provider_snapshot(country, selected, organization, environment, 1234))

            count, original = poll()
            self.assertEqual(count, 1)
            self.assertEqual(poll(), (0, original))
            for args in (("other-office",), ("office", "other"), ("office", alias, "prod")):
                with self.assertRaises(ValueError):
                    poll(*args)
            for k, v in (("state", "Delivered"), ("state", "Selected synthetic sale pending confirmation"),
                         ("binding", "b" * 64), ("kind", "another service"), ("source", "another journal"), ("environment", "prod")):
                with patch.dict(status, {k: v}), self.assertRaises(ValueError):
                    poll()
            self.assertEqual(read_archive(db, 25), original)
            file = Path(tmp) / "snapshot.json"
            for env in ("prod", "demo", "test"):
                file.write_text(json.dumps({**original, "environment": env}), encoding="utf-8")
                with self.assertRaises(ValueError):
                    read_snapshot(file)
