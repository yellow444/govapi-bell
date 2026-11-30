import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive


class ArchiveUtcOrderTests(TestCase):
    def test_archive_orders_by_instant_not_local_clock(self):
        # 08:00-05:00 is 13:00Z; 09:00+02:00 is only 07:00Z. Sorting the
        # original clock strings would put the second notice first.
        earlier_clock_later_instant = {
            "type": "Receipt confirmed",
            "timestamp": "2025-03-01T08:00:00-05:00",
        }
        later_clock_earlier_instant = {
            "type": "Receipt confirmed",
            "timestamp": "2025-03-01T09:00:00+02:00",
        }
        reply = {
            "kind": "outbound message event",
            "environment": "test",
            "events": [earlier_clock_later_instant, later_clock_earlier_instant],
        }
        with patch("bell.HTTPConnection") as connector:
            response = connector.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(reply).encode()
            snapshot = provider_snapshot("fi", "local-case", "local-team", "test", 8765)

        self.assertEqual(
            [item["received_at"] for item in snapshot["items"]],
            ["2025-03-01T13:00:00+00:00", "2025-03-01T07:00:00+00:00"],
        )

        with TemporaryDirectory() as tmp:
            db = Path(tmp) / "archive.sqlite"
            added, first = ingest(db, snapshot)
            self.assertEqual(added, 2)

            newest = read_archive(db, 1)
            self.assertEqual(len(newest["items"]), 1)
            top = newest["items"][0]
            self.assertEqual(top["received_at"], "2025-03-01T13:00:00+00:00")
            self.assertEqual(top, first["items"][0])

            self.assertEqual(ingest(db, snapshot), (0, first))
            after = read_archive(db, 10)
            self.assertEqual(len(after["items"]), 2)
            self.assertEqual([item["received_at"] for item in after["items"]], [
                "2025-03-01T13:00:00+00:00",
                "2025-03-01T07:00:00+00:00",
            ])
