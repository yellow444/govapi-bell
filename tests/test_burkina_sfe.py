from datetime import datetime, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import BF_APPROVED, BF_SOURCE, BF_URL, bf_observation, status_code


class BurkinaApprovalObservationTests(TestCase):
    def snapshot(self, **changes):
        status = {"country":"bf", "environment":"prod", "binding":"a"*64, "code":status_code(BF_APPROVED),
                  "approval_date":"2098-02-11", **changes}
        with patch("bell.HTTPConnection") as connector:
            response=connector.return_value.getresponse.return_value
            response.status=200
            response.read.return_value=json.dumps(status).encode()
            return provider_snapshot("bf","my-software","office","prod",8765)

    def test_stores_one_observation_with_a_distinct_government_date(self):
        with TemporaryDirectory() as d:
            db=Path(d)/"bell.db"
            added, feed=ingest(db,self.snapshot())
            self.assertEqual(added,1)
            item,=feed["items"]
            prefix,alias,day=item["id"].split(":")
            self.assertEqual((prefix,alias,day),("dgi-sfe","my-software","2098-02-11"))
            self.assertEqual(bf_observation(day),{"status":BF_APPROVED, "approval_date":day})
            self.assertEqual((feed["source"],feed["source_url"]),(BF_SOURCE,BF_URL))
            self.assertEqual(datetime.fromisoformat(item["received_at"]).utcoffset(),timedelta(0))
            self.assertEqual(ingest(db,self.snapshot()),(0,feed))
            self.assertEqual(read_archive(db,10),feed)
            for change in ({"binding":"b"*64},{"approval_date":"2098-02-12"}):
                with self.assertRaises(ValueError):
                    ingest(db,self.snapshot(**change))

    def test_invalid_outcome_environment_and_date(self):
        for changes in ({"environment":"test"},{"country":"bj"},{"code":"pending"},
                        {"approval_date":"20980211"},{"approval_date":"2098-02-30"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.snapshot(**changes)
