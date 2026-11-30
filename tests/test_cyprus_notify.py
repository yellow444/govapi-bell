import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import CY_ACCEPTED, ingest, provider_snapshot, read_archive, read_snapshot


class CyprusNotifyTests(unittest.TestCase):
    def test_only_one_local_first_observation_for_the_same_gateway_receipt(self):
        alias = "my-cy-test-email"
        status = {"country": "cy", "kind": "CY Notify TEST email request",
                  "source": "CY Notify TEST · local submission journal", "environment": "test",
                  "state": CY_ACCEPTED, "binding": "a" * 64}
        with TemporaryDirectory() as tmp, patch("bell.HTTPConnection") as connection:
            db = Path(tmp) / "bell.db"
            reply = connection.return_value.getresponse.return_value
            reply.status = 200

            def poll(organization="office", selected=alias, environment="test"):
                reply.read.return_value = json.dumps(status).encode()
                return ingest(db, provider_snapshot("cy", selected, organization, environment, 1234))

            count, original = poll()
            self.assertEqual(count, 1)
            self.assertEqual(poll(), (0, original))
            for args in (("other-office",), ("office", "other"), ("office", alias, "prod")):
                with self.assertRaises(ValueError):
                    poll(*args)
            for k, v in (("state", "Delivered"), ("state", "Email request outcome unconfirmed"),
                         ("binding", "b" * 64), ("kind", "another service"), ("environment", "prod")):
                with patch.dict(status, {k: v}), self.assertRaises(ValueError):
                    poll()
            self.assertEqual(read_archive(db, 25), original)
            file = Path(tmp) / "snapshot.json"
            for env in ("prod", "demo", "test"):
                file.write_text(json.dumps({**original, "environment": env}), encoding="utf-8")
                with self.assertRaises(ValueError):
                    read_snapshot(file)
