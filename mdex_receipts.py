"""First local observation of a correlated CARICOM MDEX TEST voyage receipt."""

from datetime import datetime, timezone
import re


COUNTRIES = ("dm", "gd", "lc")
SERVICE = "caricom-mdex"
ALIAS = "my-mdex-test"
STATES = ("SUCCESS", "INCOMPLETE", "FAILED")
SOURCE = "CARICOM MDEX TEST"
SOURCE_URL = "https://api.carimdex.org/docs/"


def check_scope(country, reference, environment):
    if country not in COUNTRIES or reference != ALIAS or environment != "test":
        raise ValueError("Select the fixed MDEX TEST voyage alias and its configured destination.")


def observation(result, country, organization):
    expected = {"country": country, "kind": "CARICOM MDEX voyage arrival", "environment": "test",
                "retrieval": "retained", "source": SOURCE, "source_url": SOURCE_URL, "events": []}
    if (set(result) != set(expected) | {"mdex_receipt", "state", "receipt_email_successful", "binding"}
            or any(result[k] != expected[k] for k in expected) or result["mdex_receipt"] is not True
            or result["state"] not in STATES or type(result["receipt_email_successful"]) is not bool
            or not isinstance(result["binding"], str) or not re.fullmatch(r"[a-f0-9]{64}", result["binding"])):
        raise ValueError("Core did not return a correlated retained MDEX TEST voyage receipt for this destination.")
    state = result["state"]
    email = "email-yes" if result["receipt_email_successful"] else "email-no"
    item = {"id": f"mdex:{state}:{email}", "subject": f"MDEX TEST receipt recorded · {state}",
            "received_at": datetime.now(timezone.utc).isoformat()}
    return {"schema": 1, "service": SERVICE, "country": country, "organization": organization, "environment": "test",
            "case_binding": [ALIAS, result["binding"]], "items": [item]}


def has_archive(connection):
    return connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='mdex_receipt'").fetchone() is not None


def read_binding(connection):
    row = connection.execute("SELECT binding FROM mdex_receipt WHERE id=1").fetchone()
    if not row or not isinstance(row[0], str) or not re.fullmatch(r"[a-f0-9]{64}", row[0]):
        raise ValueError("The MDEX archive has no receipt binding.")
    return [ALIAS, row[0]]


def receipt_item(items):
    if len(items) != 1 or set(items[0]) != {"id", "subject", "received_at"}:
        raise ValueError("Expected one MDEX receipt observation.")
    item, = items
    match = re.fullmatch(r"mdex:(SUCCESS|INCOMPLETE|FAILED):email-(?:yes|no)", item["id"])
    if not match or item["subject"] != f"MDEX TEST receipt recorded · {match[1]}":
        raise ValueError("The MDEX observation and receipt outcome differ.")
    if datetime.fromisoformat(item["received_at"]).utcoffset() != timezone.utc.utcoffset(None):
        raise ValueError("Expected a UTC timestamp for the first MDEX receipt observation.")
    return item


def archive(connection, feed):
    check_scope(feed["country"], ALIAS, feed["environment"])
    receipt_item(feed["items"])
    return {**feed, "service": SERVICE, "case_binding": read_binding(connection)}


def save(connection, snapshot, new_context):
    check_scope(snapshot["country"], ALIAS, snapshot["environment"])
    binding = snapshot.get("case_binding")
    if (not isinstance(binding, list) or len(binding) != 2 or binding[0] != ALIAS
            or not isinstance(binding[1], str) or not re.fullmatch(r"[a-f0-9]{64}", binding[1])):
        raise ValueError("Expected one MDEX receipt bound to this voyage.")
    if not new_context and not has_archive(connection):
        raise ValueError("Use a separate database for each MDEX voyage and other country services.")
    item = receipt_item(snapshot["items"])
    connection.execute("CREATE TABLE IF NOT EXISTS mdex_receipt (id INTEGER PRIMARY KEY CHECK(id=1), binding TEXT NOT NULL)")
    connection.execute("INSERT OR IGNORE INTO mdex_receipt VALUES (1, ?)", (binding[1],))
    if read_binding(connection) != binding:
        raise ValueError("The archive belongs to another MDEX receipt.")
    previous = connection.execute("SELECT id, subject, received_at FROM messages LIMIT 2").fetchall()
    if previous:
        if len(previous) != 1 or previous[0]["id"] != item["id"] or previous[0]["subject"] != item["subject"]:
            raise ValueError("The recorded MDEX receipt outcome or email indicator conflicts with the original.")
        return 0, {**snapshot, "items": [dict(previous[0])]}
    connection.execute("INSERT INTO messages VALUES (:id, :subject, :received_at)", item)
    return 1, snapshot
