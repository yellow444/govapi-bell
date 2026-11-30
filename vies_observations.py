"""One explicit VAT registration check for a local organization's own transaction."""

from contextlib import closing
from datetime import date, datetime, timezone
from http.client import HTTPConnection, HTTPException
import json
import re
from urllib.parse import urlencode


ISSUERS = {code.lower(): code for code in
           "AT BE BG CY CZ DE DK EE ES FI FR HR HU IE IT LT LU LV MT NL PL PT RO SE SI SK".split()}
ISSUERS.update(gr="EL", gb="XI")
SOURCE = "European Commission · VIES"
SOURCE_URL = "https://ec.europa.eu/taxation_customs/vies/"
EXAMPLES = {"test-valid": True, "test-invalid": False}
LABELS = {True: "VAT registration valid", False: "VAT registration invalid"}


def lookup(country, alias, organization, environment, port):
    if (country not in ISSUERS or environment not in ("test", "prod")
            or (alias in EXAMPLES) != (environment == "test")):
        raise ValueError("Choose an official TEST example or a configured production counterparty.")
    query = urlencode({"country": country, "alias": alias, "watch": "1"})
    try:
        with closing(HTTPConnection("127.0.0.1", port, timeout=22)) as connection:
            connection.request("GET", "/api/vies?" + query)
            with connection.getresponse() as response:
                if response.status != 200:
                    raise ValueError("Local Core could not provide a bound VIES result.")
                raw = response.read(4097)
                if len(raw) > 4096:
                    raise ValueError("The VIES result exceeded the expected size.")
                result = json.loads(raw)
    except (HTTPException, OSError, UnicodeError, json.JSONDecodeError):
        raise ValueError("Could not read the VIES result from local Core.") from None
    if (not isinstance(result, dict)
            or set(result) != {"issuer", "environment", "valid", "checked_on", "source", "source_url", "binding"}
            or result["issuer"] != ISSUERS[country] or result["environment"] != environment
            or result["source"] != SOURCE or result["source_url"] != SOURCE_URL
            or type(result["valid"]) is not bool or not isinstance(result["binding"], str)
            or not re.fullmatch(r"[a-f0-9]{64}", result["binding"])
            or alias in EXAMPLES and result["valid"] is not EXAMPLES[alias]):
        raise ValueError("Core did not return a matching VIES result for this issuer and environment.")
    day = result["checked_on"]
    if not isinstance(day, str) or date.fromisoformat(day).isoformat() != day:
        raise ValueError("VIES did not return a calendar date.")
    valid = result["valid"]
    item = {"id": f"vies:{day}:{'valid' if valid else 'invalid'}", "subject": LABELS[valid],
            "received_at": datetime.now(timezone.utc).isoformat()}
    return {"schema": 1, "service": "vies", "country": country, "environment": environment,
            "organization": organization, "case_binding": [alias, result["binding"]], "items": [item]}


def has_archive(connection):
    return connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='vies_case'").fetchone() is not None


def read_binding(connection):
    row = connection.execute("SELECT alias, binding FROM vies_case WHERE id = 1").fetchone()
    if row is None:
        raise ValueError("The VIES archive has no counterparty binding.")
    return list(row)


def save(connection, snapshot, new_context):
    if not new_context and not has_archive(connection):
        raise ValueError("Use a separate database for VIES and other country services.")
    binding = snapshot["case_binding"]
    connection.execute("CREATE TABLE IF NOT EXISTS vies_case "
                       "(id INTEGER PRIMARY KEY CHECK(id = 1), alias TEXT NOT NULL, binding TEXT NOT NULL)")
    connection.execute("INSERT OR IGNORE INTO vies_case VALUES (1, ?, ?)", binding)
    if read_binding(connection) != binding:
        raise ValueError("The VIES archive is bound to another counterparty or key.")
    item, = snapshot["items"]
    added = connection.execute("INSERT OR IGNORE INTO messages VALUES (:id, :subject, :received_at)", item).rowcount
    rows = connection.execute("SELECT id, subject, received_at FROM messages ORDER BY received_at DESC, id")
    return added, {**snapshot, "items": [dict(row) for row in rows]}
