from datetime import datetime, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import GD_SOURCE, GD_STATES, GD_URL, gd_observation, status_code


class BrokerObservationTests(TestCase):
    def snapshot(self, basis, **changes):
        day = "registration_expired_on" if basis == "expired" else "cancellation_effective_on"
        status = {"country":"gd", "environment":"prod", "binding":"a"*64, "code":status_code(GD_STATES[basis]),
                  day:"2096-01-19", "notice_dated_on":"2096-02-03", **changes}
        with patch("bell.HTTPConnection") as connector:
            response = connector.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(status).encode()
            return provider_snapshot("gd", "my-notice", "office", "prod", 8765)

    def test_each_outcome_preserves_the_first_observed_at_after_restart(self):
        for basis in GD_STATES:
            with self.subTest(basis=basis), TemporaryDirectory() as d:
                db = Path(d)/"bell.db"
                added, feed = ingest(db, self.snapshot(basis))
                self.assertEqual(added, 1)
                item, = feed["items"]
                prefix, alias, value = item["id"].split(":")
                self.assertEqual((prefix, alias, value), ("garfin-broker", "my-notice", basis+".2096-01-19.2096-02-03"))
                day = "registration_expired_on" if basis == "expired" else "cancellation_effective_on"
                self.assertEqual(gd_observation(value), {"status":GD_STATES[basis], day:"2096-01-19", "notice_dated_on":"2096-02-03"})
                self.assertEqual(datetime.fromisoformat(item["received_at"]).utcoffset(), timedelta())
                self.assertEqual((feed["source"],feed["source_url"]), (GD_SOURCE, GD_URL))
                self.assertEqual(ingest(db, self.snapshot(basis)), (0,feed))
                self.assertEqual(read_archive(db, 10), feed)
                for change in ({"binding":"b"*64}, {"notice_dated_on":"2096-02-02"}):
                    with self.assertRaises(ValueError):
                        ingest(db, self.snapshot(basis, **change))

    def test_wrong_scope_code_and_dates_are_refused(self):
        for changes in ({"environment":"test"},{"country":"gd-other"},{"code":"pending"},
                        {"registration_expired_on":"2096-02-30"},{"registration_expired_on":"2097-01-01"},
                        {"cancellation_effective_on":"2096-01-19"},{"notice_dated_on":"20960203"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.snapshot("expired", **changes)
