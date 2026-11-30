from contextlib import ExitStack
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from unittest import TestCase
from unittest.mock import patch

from bell import PL_BUYER_SOURCE, PL_BUYER_STATE, ingest, provider_snapshot, read_archive, read_snapshot


BUYER = {"country": "pl", "kind": "KSeF TEST buyer invoice", "environment": "test",
         "source": PL_BUYER_SOURCE, "state": PL_BUYER_STATE, "binding": "a" * 64, "events": []}
SENDER = {"environment": "TEST", "form": "FA(3)", "state": "acknowledged",
          "operation": "my-sender", "completed_utc": "2020-05-06T11:12:13+02:00"}
BUYER_PATH = "/api/provider-status?country=pl&reference=my-buyer&watch=1"
SENDER_PATH = "/api/ksef-test/applications/my-sender"
CLI = Path(__file__).resolve().parents[1] / "bell.py"


class PolishBuyerTests(TestCase):
    def test_cli_buyer_and_legacy_sender_stay_separate_across_restarts(self):
        paths = []

        class FakeCore(BaseHTTPRequestHandler):
            def do_GET(self):
                paths.append(self.path)
                body = {BUYER_PATH: BUYER, SENDER_PATH: SENDER}.get(self.path)
                self.send_response(200 if body else 404)
                self.end_headers()
                self.wfile.write(json.dumps(body).encode())

            def log_message(self, *args):
                pass

        with TemporaryDirectory() as tmp, ExitStack() as service:
            server = service.enter_context(ThreadingHTTPServer(("127.0.0.1", 0), FakeCore))
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            service.callback(thread.join, 2)
            service.callback(server.shutdown)
            buyer, sender = (Path(tmp) / name for name in ("buyer.db", "sender.db"))

            def run(db, *args, success=True):
                result = subprocess.run([sys.executable, str(CLI), "--db", str(db), "--output", "-", *args],
                                        capture_output=True, text=True, timeout=15)
                if not success:
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("separate archives", result.stderr)
                    return
                self.assertEqual(result.returncode, 0, result.stderr)
                return json.loads(result.stdout), result.stderr

            options = ["--organization", "office", "--environment", "test", "--core-port", str(server.server_port)]
            buyer_args = ["--provider-events", "pl", "--reference", "my-buyer", *options]
            sender_args = ["--ksef-receipt", "--reference", "my-sender", *options]
            first, summary = run(buyer, *buyer_args)
            self.assertIn("added 1", summary)
            self.assertEqual(set(first), {"schema", "country", "organization", "environment", "items", "case_binding"})
            self.assertEqual(first["case_binding"], ["my-buyer", BUYER["binding"]])
            self.assertEqual(len(first["items"]), 1)
            item = first["items"][0]
            self.assertEqual(set(item), {"id", "subject", "received_at"})
            self.assertEqual((item["id"], item["subject"]),
                             ("ksef-buyer:my-buyer:available", "my-buyer · " + PL_BUYER_STATE))
            self.assertEqual(datetime.fromisoformat(item["received_at"]).utcoffset(), timedelta(0))
            again, summary = run(buyer, *buyer_args)
            self.assertIn("added 0", summary)
            self.assertEqual(again, first)
            self.assertEqual(run(buyer, "--read")[0], first)
            legacy, _ = run(sender, *sender_args)
            self.assertNotIn("case_binding", legacy)
            self.assertEqual(legacy["items"], [{"id": "receipt:my-sender:upo-matched",
                                                "subject": "my-sender · Invoice receipt matched",
                                                "received_at": "2020-05-06T09:12:13+00:00"}])
            run(buyer, *sender_args, success=False)
            run(sender, *buyer_args, success=False)
            self.assertEqual(run(sender, "--read")[0], legacy)
            self.assertEqual(run(buyer, "--read")[0], first)
            self.assertEqual(paths, [BUYER_PATH, BUYER_PATH, SENDER_PATH, SENDER_PATH, BUYER_PATH])

    def test_unmatched_status_and_new_buyer_identity_rejected(self):
        with TemporaryDirectory() as tmp, patch("bell.HTTPConnection") as http:
            db = Path(tmp) / "buyer.db"
            response = http.return_value.getresponse.return_value
            response.status = 200

            def snapshot(alias="my-buyer", **changes):
                response.read.return_value = json.dumps({**BUYER, **changes}).encode()
                return provider_snapshot("pl", alias, "office", "test", 8765, ksef_buyer=True)

            first = ingest(db, snapshot())[1]
            for changes in ({"country": "de"}, {"environment": "prod"}, {"kind": "FA(3)"},
                            {"source": "other"}, {"state": "acknowledged"}, {"events": [{}]},
                            {"binding": None}, {"binding": "f" * 63}, {"binding": "G" * 64}):
                with self.subTest(changes=changes), self.assertRaises(ValueError):
                    snapshot(**changes)
            for change in ({"alias": "my-second"}, {"binding": "b" * 64}):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    ingest(db, snapshot(**change))
            self.assertEqual(read_archive(db, 1), first)
            for alias, environment in (("my-buyer", "prod"), ("000", "test")):
                with self.assertRaises(ValueError):
                    provider_snapshot("pl", alias, "office", environment, 8765, ksef_buyer=True)

            file = Path(tmp) / "editable.json"
            for feed in (first, {k: v for k, v in first.items() if k != "case_binding"}):
                file.write_text(json.dumps(feed), encoding="utf-8")
                with self.assertRaises(ValueError):
                    read_snapshot(file)
            empty_legacy = Path(tmp) / "empty-legacy.db"
            ingest(empty_legacy, {k: ([] if k == "items" else v) for k, v in first.items() if k != "case_binding"})
            with self.assertRaisesRegex(ValueError, "separate archives"):
                ingest(empty_legacy, snapshot())
