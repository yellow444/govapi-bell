from datetime import datetime, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive, read_snapshot
from public_case_watch import SN_OUTCOME, SN_SOURCE, SN_URL, sn_observation, status_code


class AppealObservationTests(TestCase):
    def snapshot(self, alias="my-appeal", **updates):
        body = {"country": "sn", "environment": "prod", "binding": "a" * 64, "code": status_code(SN_OUTCOME),
                "filing_received_on": "2099-06-03", "decision_date": "2099-06-12", **updates}
        with patch("bell.HTTPConnection") as connector:
            response = connector.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(body).encode()
            return provider_snapshot("sn", alias, "my-office", "prod", 8765)

    def test_dates_and_first_observation_are_independently_recoverable(self):
        with TemporaryDirectory() as directory:
            db = Path(directory) / "appeal.sqlite"
            added, feed = ingest(db, self.snapshot())
            self.assertEqual(added, 1)
            self.assertEqual((feed["source"], feed["source_url"]), (SN_SOURCE, SN_URL))
            self.assertEqual(feed["case_binding"], ["my-appeal", "a" * 64])
            item, = feed["items"]
            prefix, alias, dates = item["id"].split(":")
            self.assertEqual((prefix, alias), ("arcop-appeal", "my-appeal"))
            self.assertEqual(sn_observation(dates), {"status": SN_OUTCOME, "filing_received_on": "2099-06-03",
                                                     "decision_date": "2099-06-12"})
            self.assertEqual(datetime.fromisoformat(item["received_at"]).utcoffset(), timedelta())
            self.assertEqual(item["subject"], "my-appeal · " + SN_OUTCOME)
            self.assertEqual(ingest(db, self.snapshot()), (0, feed))
            for change in ({"binding": "b" * 64}, {"alias": "other"}, {"decision_date": "2099-06-13"},
                           {"filing_received_on": "2099-06-04"}):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    ingest(db, self.snapshot(**change))
            self.assertEqual(read_archive(db, 10), feed)
            file = Path(directory) / "export.json"
            file.write_text(json.dumps(feed), encoding="utf-8")
            with self.assertRaises(ValueError):
                read_snapshot(file)

    def test_calendar_chronology_scope_and_outcome(self):
        for change in ({"filing_received_on": "2099-06-13"}, {"filing_received_on": "2099-02-30"},
                       {"decision_date": "20990612"}, {"decision_date": None}, {"environment": "test"},
                       {"country": "tl"}, {"code": "appeal-notified"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.snapshot(**change)
        same = sn_observation("2099-06-12.2099-06-12")
        self.assertEqual(same["filing_received_on"], same["decision_date"])
