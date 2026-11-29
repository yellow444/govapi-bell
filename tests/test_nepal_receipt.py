"""Generate a private, synthetic sale exchange and archive it without a network call."""

import base64
import json
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from uuid import uuid4

from bell import ingest, read_archive, read_snapshot
from receipt_snapshot import snapshot


class NepalReceiptTests(unittest.TestCase):
    def setUp(self):
        self.bill = {"seller_pan": str(1).zfill(9), "fiscal_year": "fixture-year",
                     "invoice_number": "fixture-" + uuid4().hex}
        self.config = {"country": "np", "organization": "billing-team", "environment": "test",
                       "references": {"my-bill": self.bill.copy()}}
        self.request = {"method": "POST", "url": "https://cbapi.ird.gov.np/api/bill",
                        "postData": {"mimeType": "application/json", "text": json.dumps(self.bill)}}

    def archive(self, body="200", request=None, status=200, encoding=None):
        content = {"text": body}
        if encoding:
            content.update(text=base64.b64encode(body.encode()).decode(), encoding=encoding)
        entry = {"request": self.request if request is None else request,
                 "response": {"status": status, "content": content}}
        return {"log": {"entries": [entry]}}

    def match(self, har):
        return snapshot(self.config, "my-bill", json.dumps(har))

    def test_archive_preserves_source_and_deduplicates_per_outcome(self):
        for env in ("test", "prod"):
            with self.subTest(env=env), tempfile.TemporaryDirectory() as folder:
                self.config["environment"] = env
                db = Path(folder, "bell.sqlite")
                for body, code in (("200", "bill-report-succeeded"), ("101", "bill-number-already-exists")):
                    event = self.match(self.archive(body, encoding="base64"))
                    self.assertEqual(event["items"][0]["id"], "receipt:my-bill:" + code)
                    self.assertEqual(ingest(db, event)[0], 1)
                    repeated = self.match(self.archive(body))
                    added, feed = ingest(db, repeated)
                    self.assertEqual(added, 0)
                    self.assertIn(event["items"][0], feed["items"])
                restored = read_archive(db, 10)
                self.assertEqual(restored, feed)
                self.assertEqual((restored["environment"], restored["environment_source"]), (env, "operator-declared"))
                self.assertEqual(len(restored["items"]), 2)
                for private_value in self.bill.values():
                    self.assertNotIn(private_value, json.dumps(restored))

    def test_rejects_wrong_route_code_scope_or_pairing(self):
        ambiguous = self.archive()
        ambiguous["log"]["entries"].append(deepcopy(ambiguous["log"]["entries"][0]))
        wrong = [ambiguous, 200, self.archive(status=500)]
        for body in ('"200"', "200.0", "true", "100", "102", "103", "104", "{}", "[]"):
            wrong.append(self.archive(body))
        for change in ({"url": self.request["url"] + "return"}, {"url": self.request["url"] + "?profile=test"},
                       {"method": "GET"}, {"postData": {}}, {"postData": {"text": "null"}}):
            wrong.append(self.archive(request={**self.request, **change}))
        for field in self.bill:
            other = {**self.bill, field: self.bill[field] + "1"}
            wrong.append(self.archive(request={**self.request, "postData": {"text": json.dumps(other)}}))
        for index, har in enumerate(wrong):
            with self.subTest(case=index), self.assertRaises(ValueError):
                self.match(har)

    def test_rejects_false_archive_provenance_and_arbitrary_output_text(self):
        event = self.match(self.archive())
        for change in ({"environment_source": "provider"}, {"environment_source": None}, {"environment": "demo"},
                       {"items": [{**event["items"][0], "subject": "arbitrary text"}]}):
            with tempfile.TemporaryDirectory() as folder:
                source = Path(folder, "snapshot.json")
                source.write_text(json.dumps({**event, **change}), encoding="utf-8")
                with self.assertRaises(ValueError):
                    read_snapshot(source)


if __name__ == "__main__":
    unittest.main()
