import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bell import ingest, read_archive, read_snapshot
from madrid_observations import lookup, observation


FIRST = {"key": "1" * 64, "code": "GP18N", "recorded_on": "2026-03-01", "published_on": "2026-03-05"}
SECOND = {"key": "2" * 64, "code": "RFNP", "recorded_on": "2026-04-04", "published_on": "2026-04-05",
          "notified_on": "2026-04-03"}
BODY = {"country": "ch", "environment": "prod", "source": "madrid", "binding": "a" * 64,
        "extract_date": "2026-03-06", "events": [FIRST]}


def snapshot(*events, extract_date="2026-04-06", alias="my-mark", binding="a" * 64):
    return observation({**BODY, "extract_date": extract_date, "binding": binding, "events": list(events)},
                       "ch", alias, "one-office", "prod")


class MadridObservations(TestCase):
    def test_retains_first_times_and_adds_actions_from_next_extract(self):
        with TemporaryDirectory() as directory:
            db = Path(directory) / "one.sqlite"
            initial = snapshot(FIRST, extract_date="2026-03-06")
            self.assertEqual(ingest(db, initial), (1, initial))
            self.assertEqual(ingest(db, snapshot(FIRST)), (0, initial))
            added, feed = ingest(db, snapshot(FIRST, SECOND))
            self.assertEqual(added, 1)
            first, = [item for item in feed["items"] if item["key"] == FIRST["key"]]
            self.assertEqual(first, initial["items"][0])
            self.assertEqual(read_archive(db, 2), feed)

    def test_fails_atomically_on_conflicts_and_rejects_case_switch(self):
        with TemporaryDirectory() as directory:
            db = Path(directory) / "one.sqlite"
            initial = snapshot(FIRST)
            ingest(db, initial)
            for conflicting in (
                snapshot(SECOND, {**FIRST, "recorded_on": "2026-02-28"}),
                snapshot(SECOND, {**FIRST, "notified_on": "2026-03-03"}),
                snapshot(SECOND, alias="other-alias"),
                snapshot(SECOND, binding="b" * 64),
            ):
                with self.assertRaises(ValueError):
                    ingest(db, conflicting)
                self.assertEqual(read_archive(db, 10), initial)

    def test_matches_the_watch_route_and_rejects_unpublished_or_malformed_actions(self):
        with patch("madrid_observations.HTTPConnection") as connector:
            connection = connector.return_value
            response = connection.getresponse.return_value.__enter__.return_value
            response.status = 200
            response.read.return_value = json.dumps(BODY).encode()
            result = lookup("ch", "my-mark", "one-office", "prod", 8765)
            connection.request.assert_called_once_with("GET", "/api/provider-status?country=ch&reference=my-mark&watch=1")
            self.assertEqual(result["items"][0]["key"], FIRST["key"])
        granted = snapshot({**SECOND, "code": "R18NV"})
        self.assertEqual(granted["items"][0]["code"], "R18NV")
        for events in (
            [FIRST, FIRST],
            [SECOND],
            [{**FIRST, "notified_on": None}],
            [{**FIRST, "recorded_on": "2026-02-30"}],
            [{**FIRST, "code": "EXN"}],
            [],
        ):
            with self.assertRaises(ValueError):
                observation({**BODY, "events": events}, "ch", "my-mark", "one-office", "prod")

    def test_rejects_manual_import_to_the_source_specific_archive(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "fake.json"
            path.write_text(json.dumps(snapshot(FIRST)), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "--madrid"):
                read_snapshot(path)
