import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bell import ingest, provider_snapshot
from public_case_watch import WIPO_CASES, WIPO_LABELS, WIPO_SOURCES


class NationalDomainCases(TestCase):
    def test_only_supported_outcomes_enter_the_selected_country_archive(self):
        for country, (_, outcomes) in WIPO_CASES.items():
            for code in WIPO_LABELS:
                body = {"country": country, "environment": "prod", "binding": "a" * 64, "code": code}
                if code != "terminated":
                    body["decision_date"] = "2099-04-10"
                with self.subTest(country=country, code=code), patch("bell.HTTPConnection") as connector:
                    reply = connector.return_value.getresponse.return_value
                    reply.status = 200
                    reply.read.return_value = json.dumps(body).encode()
                    if code not in outcomes:
                        with self.assertRaises(ValueError):
                            provider_snapshot(country, "my-domain", "my-office", "prod", 8765)
                        continue
                    snapshot = provider_snapshot(country, "my-domain", "my-office", "prod", 8765)
                    with TemporaryDirectory() as work:
                        path = Path(work) / "one.sqlite"
                        created, first = ingest(path, snapshot)
                        repeated, second = ingest(path, snapshot)
                        self.assertEqual((created, repeated), (1, 0))
                        self.assertEqual(first, second)
                        self.assertEqual(first["source"], WIPO_SOURCES[country][0])
                        self.assertTrue(first["items"][0]["id"].startswith(f"wipo-{country}:my-domain:"))
