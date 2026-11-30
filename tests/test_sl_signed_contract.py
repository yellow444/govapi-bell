import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bell import ingest, provider_snapshot
from public_case_watch import SL_SIGNED, SL_SOURCE, status_code


class SignedContract(TestCase):
    def test_writes_one_signature_date(self):
        with patch("bell.HTTPConnection") as connector, TemporaryDirectory() as work:
            reply = connector.return_value.getresponse.return_value
            reply.status = 200
            body = {"country":"sl","environment":"prod","binding":"a"*64,"code":status_code(SL_SIGNED)}
            reply.read.return_value = json.dumps({**body,"contract_signed_on":"2021-05-12"}).encode()
            source = provider_snapshot("sl","my-award","one-office","prod",8765)
            db = Path(work)/"one.sqlite"
            first, saved = ingest(db,source)
            repeat, again = ingest(db,source)
            self.assertEqual((first,repeat), (1,0))
            self.assertEqual(saved,again)
            self.assertEqual(saved["source"],SL_SOURCE)
            self.assertEqual(saved["items"][0]["id"],"nppa-contract:my-award:2021-05-12")
            for value in ("1970-01-01","2022-04-15",None):
                reply.read.return_value = json.dumps({**body,"contract_signed_on":value}).encode()
                with self.assertRaises(ValueError):
                    provider_snapshot("sl","my-award","one-office","prod",8765)
