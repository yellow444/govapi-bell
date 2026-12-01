import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import LB_SOURCE, LB_STATES, LB_URL, status_code


AWARD = {"status": LB_STATES["award"], "date": "2026-03-01"}
SIGNED = {"status": LB_STATES["signed"], "date": "2026-03-06"}


class LebanonProcurementWatch(TestCase):
    def snapshot(self, history, alias="my-lot", binding="a" * 64, code=None):
        body = {"country": "lb", "environment": "prod", "binding": binding,
                "code": code or status_code(history[-1]["status"]), "published_history": history}
        with patch("bell.HTTPConnection") as connector:
            response = connector.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(body).encode()
            return provider_snapshot("lb", alias, "one-office", "prod", 8765)

    def test_adds_one_stage_then_zero_on_repeat_and_preserves_original_observation(self):
        with TemporaryDirectory() as directory:
            archive = Path(directory) / "lot.sqlite"
            added, first = ingest(archive, self.snapshot([AWARD]))
            self.assertEqual(added, 1)
            added, second = ingest(archive, self.snapshot([AWARD, SIGNED]))
            self.assertEqual(added, 1)
            self.assertEqual({row["id"] for row in second["items"]},
                             {"lb-ppa:my-lot:award.2026-03-01", "lb-ppa:my-lot:signed.2026-03-06"})
            self.assertIn(first["items"][0], second["items"])
            self.assertEqual(ingest(archive, self.snapshot([AWARD, SIGNED])), (0, second))
            self.assertEqual(ingest(archive, self.snapshot([AWARD])), (0, second))
            self.assertEqual((second["source"], second["source_url"]), (LB_SOURCE, LB_URL))
            self.assertEqual(read_archive(archive, 25), second)

    def test_refuses_a_revised_stage_or_binding_without_changing_archive(self):
        with TemporaryDirectory() as directory:
            archive = Path(directory) / "lot.sqlite"
            original = ingest(archive, self.snapshot([AWARD, SIGNED]))[1]
            for changed in (
                self.snapshot([{**AWARD, "date": "2026-02-28"}, SIGNED]),
                self.snapshot([AWARD, {**SIGNED, "date": "2026-03-07"}]),
                self.snapshot([AWARD], alias="other-lot"),
                self.snapshot([AWARD], binding="b" * 64),
            ):
                with self.assertRaises(ValueError):
                    ingest(archive, changed)
                self.assertEqual(read_archive(archive, 25), original)

    def test_accepts_late_award_publication_after_signature(self):
        delayed_award = {**AWARD, "date": "2026-03-10"}
        earlier_signature = {**SIGNED, "date": "2026-03-06"}
        snapshot = self.snapshot([delayed_award, earlier_signature])
        self.assertEqual([item["id"] for item in snapshot["items"]], [
            "lb-ppa:my-lot:award.2026-03-10",
            "lb-ppa:my-lot:signed.2026-03-06",
        ])

    def test_requires_stage_order_and_matching_summary(self):
        for history, code in (
            ([SIGNED], None),
            ([AWARD, AWARD], None),
            ([AWARD, {**SIGNED, "date": "2026-02-30"}], None),
            ([SIGNED, AWARD], status_code(AWARD["status"])),
        ):
            with self.assertRaises(ValueError):
                self.snapshot(history, code=code)
