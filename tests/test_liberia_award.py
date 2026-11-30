import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import LIBERIA_AWARD, LIBERIA_SOURCE, liberia_observation_times, status_code


class LiberiaAwardArchiveTests(unittest.TestCase):
    def test_retained_award_and_publication_times_do_not_replace_observation_time(self):
        with TemporaryDirectory() as tmp, patch("bell.HTTPConnection") as connection:
            db = Path(tmp) / "awards.db"
            reply = connection.return_value.getresponse.return_value
            reply.status = 200
            award = "2099-01-01T01:01:01Z"
            publication = "2099-01-08T12:00:00Z"
            def poll(binding, posted):
                reply.read.return_value = json.dumps({"country": "lr", "environment": "prod", "code": status_code(LIBERIA_AWARD),
                    "binding": binding, "award_at": award, "package_published_at": posted}).encode()
                return ingest(db, provider_snapshot("lr", "my-award", "office", "prod", 8765))

            added, archive = poll("1" * 64, publication)
            self.assertEqual((added, archive["source"]), (1, LIBERIA_SOURCE))
            self.assertEqual(poll("1" * 64, publication), (0, archive))
            item = archive["items"][0]
            times = liberia_observation_times(item["id"].split(":")[2])
            self.assertEqual(times, {"award_at": award, "package_published_at": publication})
            self.assertNotIn(item["received_at"], times.values())
            with self.assertRaises(ValueError):
                poll("2" * 64, publication)
            with self.assertRaises(ValueError):
                poll("1" * 64, award)
            self.assertEqual(read_archive(db, 10), archive)
