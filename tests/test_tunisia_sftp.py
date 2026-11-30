from datetime import datetime
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bell import TN_STATE, TN_SOURCE, provider_snapshot, ingest, read_archive


class TunisiaBellTests(TestCase):
    def test_one_retained_source_and_unchanged_first_observation(self):
        status = {"country":"tn", "kind":"El Fatoora retained SFTP response", "environment":"test",
                  "environment_source":"operator-declared", "state":TN_STATE, "source":TN_SOURCE,
                  "reference_date_printed":"020426", "binding":"a"*64}
        with TemporaryDirectory() as tmp, patch("bell.HTTPConnection") as http:
            db = Path(tmp)/"archive.sqlite"
            reply=http.return_value.getresponse.return_value
            reply.status=200
            def snapshot(**change):
                reply.read.return_value=json.dumps({**status, **change}).encode()
                return provider_snapshot("tn","my-invoice","office","test",8765)
            added, first=ingest(db,snapshot())
            self.assertEqual(added,1)
            self.assertEqual(ingest(db,snapshot()),(0,first))
            self.assertEqual(read_archive(db,1),first)
            self.assertEqual(first["environment_source"],"operator-declared")
            self.assertEqual(datetime.fromisoformat(first["items"][0]["received_at"]).utcoffset().total_seconds(),0)
            for change in ({"reference_date_printed":"030426"},{"binding":"b"*64}):
                with self.assertRaises(ValueError):
                    ingest(db,snapshot(**change))
            for change in ({"source":"other"},{"environment":"prod"},{"reference_date_printed":"310226"}):
                with self.assertRaises(ValueError):
                    snapshot(**change)
