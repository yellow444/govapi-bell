from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from unittest.mock import patch

from bell import ingest, provider_snapshot, read_archive
from public_case_watch import COMPANY_REGISTERS


class CompanyArchiveTests(unittest.TestCase):
    def test_first_observation_of_each_state_for_one_company(self):
        for country in ("pg", "sb"):
            with self.subTest(country=country), TemporaryDirectory() as directory, patch("bell.HTTPConnection") as http:
                db = Path(directory) / "company.db"
                response = http.return_value.getresponse.return_value
                response.status = 200

                def poll(code, binding="1" * 64):
                    response.read.return_value = json.dumps({"country": country, "environment": "prod",
                                                             "code": code, "binding": binding}).encode()
                    return ingest(db, provider_snapshot(country, "my-company", "office", "prod", 8765))

                inserted, first = poll("registered")
                self.assertEqual((inserted, first["source"]), (1, COMPANY_REGISTERS[country][0]))
                self.assertEqual(poll("registered"), (0, first))
                inserted, changed = poll("removed")
                self.assertEqual((inserted, len(changed["items"])), (1, 2))
                self.assertEqual(poll("removed"), (0, changed))
                with self.assertRaises(ValueError):
                    poll("registered", "2" * 64)
                self.assertEqual(read_archive(db, 10), changed)
