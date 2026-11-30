import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import bell
import vies_observations as vies


class Response:
    status = 200

    def __init__(self, value):
        self.body = json.dumps(value).encode()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size):
        return self.body[:size]


class ViesObservationTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.db = self.root / "one.sqlite"

    def lookup(self, alias="test-valid", env="test", **overrides):
        data = {"issuer": "DE", "environment": env, "source": vies.SOURCE, "source_url": vies.SOURCE_URL,
                "checked_on": "2096-08-03", "valid": True, "binding": "a" * 64, **overrides}
        with patch.object(vies, "HTTPConnection") as constructor:
            conn = constructor.return_value
            conn.getresponse.return_value = Response(data)
            result = vies.lookup("de", alias, "office", env, 8999)
            conn.request.assert_called_once_with("GET", "/api/vies?country=de&alias=" + alias + "&watch=1")
            return result

    def test_idempotent_per_provider_date_and_result_then_reopen(self):
        first = self.lookup("buyer", "prod")
        added, feed = bell.ingest(self.db, first)
        self.assertEqual(added, 1)
        again = self.lookup("buyer", "prod")
        self.assertEqual(bell.ingest(self.db, again), (0, feed))
        for change in ({"valid": False}, {"checked_on": "2096-08-04"}):
            self.assertEqual(bell.ingest(self.db, self.lookup("buyer", "prod", **change))[0], 1)
        reopened = bell.read_archive(self.db, 25)
        self.assertEqual(len(reopened["items"]), 3)
        self.assertEqual(reopened["case_binding"], first["case_binding"])
        self.assertEqual(set(reopened["items"][0]), {"id", "subject", "received_at"})
        self.assertEqual(len(bell.read_archive(self.db, 1)["items"]), 1)
        self.assertEqual(bell.ingest(self.db, first)[1], reopened)

    def test_archive_cannot_change_identity_organization_country_environment_or_service(self):
        base = self.lookup()
        bell.ingest(self.db, base)
        for override in ({"case_binding": ["test-invalid", "a" * 64]}, {"case_binding": ["test-valid", "b" * 64]},
                         {"organization": "other"}, {"country": "pl"}, {"environment": "prod"}):
            with self.subTest(change=tuple(override)), self.assertRaises(ValueError):
                bell.ingest(self.db, {**base, **override})
        ordinary = {k: v for k, v in base.items() if k not in ("service", "case_binding")}
        with self.assertRaises(ValueError):
            bell.ingest(self.db, ordinary)
        other = self.root / "national.sqlite"
        bell.ingest(other, ordinary)
        with self.assertRaises(ValueError):
            bell.ingest(other, base)
        feed = self.root / "export.json"
        bell.export(feed, bell.read_archive(self.db, 10))
        with self.assertRaisesRegex(ValueError, "Use --vies"):
            bell.read_snapshot(feed)

    def test_no_observation_for_fault_or_unbound_response(self):
        for changed in ({"valid": 1}, {"issuer": "XI"}, {"checked_on": "20960803"}, {"binding": "irrelevant"},
                        {"name": "unrequested"}, {"source_url": "https://example.invalid"}, {"valid": False}):
            with self.subTest(fields=tuple(changed)), self.assertRaises(ValueError):
                self.lookup(**changed)
        with patch.object(vies, "HTTPConnection") as connection:
            for alias, env in (("test-valid", "prod"), ("buyer", "test"), ("buyer", "demo")):
                with self.assertRaises(ValueError):
                    vies.lookup("de", alias, "office", env, 8999)
            connection.assert_not_called()
        self.assertFalse(self.db.exists())
