import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import IR_FAILED, IR_SUCCESS, IR_LIFECYCLE, IR_LIFECYCLE_SOURCE, status_code


class IranInvoiceObservationTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db = Path(directory.name) / "office.sqlite"

    def snapshot(self, source, environment="prod", result=IR_SUCCESS):
        status = {"country": "ir", "environment": environment, "code": status_code(result),
                  "binding": "a" * 64, "environment_source": source}
        with patch("bell.HTTPConnection") as client:
            response = client.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(status).encode()
            return provider_snapshot("ir", "my-invoice", "office", environment, 8765)

    def test_retained_and_production_records_use_distinct_sources(self):
        for env in ("specimen", "test", "prod"):
            self.assertEqual(self.snapshot("operator-declared", env)["environment_source"], "operator-declared")
        self.assertEqual(self.snapshot("provider-endpoint")["environment_source"], "provider-endpoint")
        for source, env in (("provider-endpoint", "test"), ("provider-endpoint", "specimen"),
                            ("operator-declared", "demo"), (None, "prod"), ("server", "prod")):
            with self.subTest(source=source, env=env), self.assertRaises(ValueError):
                self.snapshot(source, env)
        for env in ("test", "specimen"):
            with self.subTest(env=env), self.assertRaises(ValueError):
                ingest(self.db, {**self.snapshot("operator-declared", env), "environment_source": "provider-endpoint"})

    def test_both_observation_orders_survive_restart_and_conflicting_terminal(self):
        for first, later in (("provider-endpoint", "operator-declared"), ("operator-declared", "provider-endpoint")):
            db = self.db.with_name(first)
            initial = self.snapshot(first)
            initial["items"][0]["received_at"] = "2024-01-01T10:00:00+00:00"
            added, feed = ingest(db, initial)
            self.assertEqual(added, 1)
            self.assertEqual(feed["environment_source"], first)
            self.assertEqual(ingest(db, self.snapshot(later)), (0, feed))
            with self.assertRaises(ValueError):
                ingest(db, self.snapshot(later, result=IR_FAILED))
            self.assertEqual(read_archive(db, 10), feed)

    def test_distinct_lifecycle_states_keep_their_first_observation_time(self):
        first = self.snapshot("operator-declared", "specimen", IR_LIFECYCLE["AWAITING_REACTION"])
        second = self.snapshot("operator-declared", "specimen", IR_LIFECYCLE["APPROVED"])
        self.assertEqual(ingest(self.db, first)[0], 1)
        count, feed = ingest(self.db, second)
        self.assertEqual((count, len(feed["items"]), feed["source"]), (1, 2, IR_LIFECYCLE_SOURCE))
        self.assertEqual(ingest(self.db, first), (0, feed))
        self.assertEqual(read_archive(self.db, 10), feed)
        with self.assertRaises(ValueError):
            ingest(self.db, self.snapshot("operator-declared", "specimen", IR_SUCCESS))

    def test_legacy_read_and_later_live_check_preserve_the_original_source(self):
        _, old = ingest(self.db, self.snapshot("operator-declared"))
        # v0.34 stored the observation and binding, with no provenance table.
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("DROP TABLE ir_observation_source")
            db.commit()
        self.assertEqual(read_archive(self.db, 10), old)
        self.assertEqual(ingest(self.db, self.snapshot("provider-endpoint")), (0, old))
        self.assertEqual(read_archive(self.db, 10), old)

    def test_simultaneous_routes_cannot_relabel_the_first_item(self):
        captures = [self.snapshot(source) for source in ("operator-declared", "provider-endpoint")]
        rendezvous = Barrier(len(captures))
        def save(capture):
            rendezvous.wait(timeout=10)
            return ingest(self.db, capture)
        with ThreadPoolExecutor(max_workers=2) as workers:
            results = list(workers.map(save, captures))
        counts = [count for count, _ in results]
        self.assertCountEqual(counts, [0, 1])
        first = captures[counts.index(1)]
        saved = read_archive(self.db, 10)
        self.assertEqual(saved["environment_source"], first["environment_source"])
        self.assertEqual(saved["items"], first["items"])
        self.assertEqual(results[0][1], results[1][1])
