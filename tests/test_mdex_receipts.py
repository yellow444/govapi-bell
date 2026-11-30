import json
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from bell import ingest, provider_snapshot, read_archive, read_snapshot
from mdex_receipts import ALIAS, COUNTRIES, SOURCE, SOURCE_URL, STATES


class MdexReceipts(TestCase):
    def snapshot(self, country="dm", outcome="SUCCESS", email=True, reference=ALIAS, environment="test", http=200, **extra):
        body = {"country": country, "kind": "CARICOM MDEX voyage arrival", "state": outcome, "environment": "test",
                "retrieval": "retained", "source": SOURCE, "source_url": SOURCE_URL, "receipt_email_successful": email,
                "binding": "a" * 64, "events": [], "mdex_receipt": True, **extra}
        with patch("bell.HTTPConnection") as connector:
            response = connector.return_value.getresponse.return_value
            response.read.return_value = json.dumps(body).encode()
            response.status = http
            result = provider_snapshot(country, reference, "my-office", environment, 8765, mdex_receipt=True)
            method, path = connector.return_value.request.call_args.args[:2]
            self.assertEqual((method, urlsplit(path).path), ("GET", "/api/provider-status"))
            self.assertEqual(parse_qs(urlsplit(path).query), {"country": [country], "reference": [ALIAS], "watch": ["1"]})
            return result

    def test_outcome_and_email_are_independent_for_all_three_destinations(self):
        for country in COUNTRIES:
            for state in STATES:
                for email in (True, False):
                    with self.subTest(country=country, state=state, email=email), TemporaryDirectory() as d:
                        db = Path(d) / "one.sqlite"
                        first = self.snapshot(country, state, email)
                        self.assertEqual(ingest(db, first), (1, first))
                        item, = first["items"]
                        self.assertEqual(item["id"], f"mdex:{state}:" + ("email-yes" if email else "email-no"))
                        self.assertEqual(item["subject"], f"MDEX TEST receipt recorded · {state}")
                        self.assertEqual(datetime.fromisoformat(item["received_at"]).utcoffset(), timedelta())
                        self.assertEqual(first["case_binding"], [ALIAS, "a" * 64])
                        self.assertEqual(first["service"], "caricom-mdex")
                        self.assertEqual(ingest(db, self.snapshot(country, state, email)), (0, first))
                        self.assertEqual(read_archive(db, 10), first)

    def test_no_observation_for_an_unbound_receipt_or_unexpected_country_record(self):
        for change in ({"mdex_receipt": False}, {"mdex_receipt": 1}, {"email": 1}, {"email": None}, {"outcome": "Prepared"},
                       {"retrieval": "local-journal"}, {"binding": "x"*64}, {"events": [{"type": "delivered"}]},
                       {"source": "other"}, {"source_url": "https://example.invalid"}, {"kind": "bank registration"},
                       {"transactionId": "outside-output-contract"}, {"environment": "prod"}, {"reference": "other"},
                       {"country": "gb"}, {"http": 503}):
            with self.subTest(change=tuple(change)), self.assertRaises(ValueError):
                self.snapshot(**change)

    def test_separate_one_immutable_receipt_from_other_voyages_and_services(self):
        with TemporaryDirectory() as d:
            db, other = Path(d) / "one.sqlite", Path(d) / "other.sqlite"
            original = self.snapshot()
            ingest(db, original)
            ordinary = {"schema": 1, "country": "dm", "organization": "my-office", "environment": "test", "items": []}
            for changed in (self.snapshot("lc"), self.snapshot(outcome="INCOMPLETE"), self.snapshot(email=False),
                            self.snapshot(binding="b"*64), {**original, "organization":"another-office"}, ordinary):
                with self.assertRaises(ValueError):
                    ingest(db, changed)
            self.assertEqual(read_archive(db, 10), original)
            ingest(other, ordinary)
            with self.assertRaises(ValueError):
                ingest(other, original)
            file = Path(d) / "import.json"
            for forged in (original, {k: v for k, v in original.items() if k != "service"}):
                file.write_text(json.dumps(forged), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Use --mdex"):
                    read_snapshot(file)
