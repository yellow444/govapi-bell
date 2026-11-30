import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import ET_SOURCE, ET_STATES, ET_URL, status_code


def snapshot(label, **changes):
    status = {"country": "et", "environment": "prod", "binding": "a" * 64, "code": status_code(label), **changes}
    with patch("bell.HTTPConnection") as connector:
        response = connector.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = json.dumps(status).encode()
        return provider_snapshot("et", "my-order", "office", "prod", 8765)


class MinistryReceiptOrderObservations(TestCase):
    def test_first_local_time_per_state_and_bound_case_survive_restart(self):
        first, second = ET_STATES["Not Printed"], ET_STATES["Printed"]
        with TemporaryDirectory() as private:
            db = Path(private) / "bell.db"
            count, feed = ingest(db, snapshot(first))
            self.assertEqual(count, 1)
            self.assertEqual((feed["source"], feed["source_url"]), (ET_SOURCE, ET_URL))
            self.assertEqual(ingest(db, snapshot(first)), (0, feed))
            count, final = ingest(db, snapshot(second))
            self.assertEqual(count, 1)
            self.assertIn(feed["items"][0], final["items"])
            self.assertEqual(ingest(db, snapshot(second)), (0, final))
            self.assertEqual(ingest(db, snapshot(first)), (0, final))
            self.assertEqual(read_archive(db, 10), final)
            with self.assertRaises(ValueError):
                ingest(db, snapshot(second, binding="b" * 64))

    def test_refuses_unrecognized_status_or_context(self):
        for change in ({"country": "other"}, {"environment": "test"}, {"code": "invoice-registered"}, {"binding": ""}):
            with self.assertRaises(ValueError):
                snapshot(ET_STATES["Printed"], **change)
