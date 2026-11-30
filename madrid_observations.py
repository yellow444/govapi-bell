"""Archive first local observations of published Madrid protection actions."""

from contextlib import closing
from datetime import date, datetime, timezone
from http.client import HTTPConnection, HTTPException
import json
import re
from urllib.parse import urlencode


SERVICE = "madrid"
LABELS = {
    "GP18N": "Statement of grant of protection",
    "GPN": "Grant of protection",
    "GPON": "Grant subject to opposition",
    "ISN": "Examination complete, opposition or observations still possible",
    "RFNP": "Partial refusal of protection",
    "RFNT": "Total refusal of protection",
    "R18NP": "Partial grant following a provisional refusal",
    "R18NT": "Confirmation of total refusal",
    "R18NV": "Full grant following a provisional refusal",
    "INNP": "Partial invalidation",
    "INNT": "Total invalidation",
    "FDNP": "Further statement specifying protected goods and services",
    "FDNT": "Further statement refusing protection for all goods and services",
    "FDNV": "Further statement granting protection for all goods and services",
    "FINT": "Final statement refusing protection for all goods and services",
    "FINV": "Final statement granting protection for all goods and services",
    "FINCD": "Final decision confirming a disclaimer",
    "FINO": "Other final decision recorded",
}
ALIAS = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}")
HEX = re.compile(r"[a-f0-9]{64}")
FIELDS = {"key", "code", "recorded_on", "published_on"}
LIMIT = 4 * 1024 * 1024


def calendar_day(value):
    if not isinstance(value, str):
        return False
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def validate_scope(country, alias, environment):
    if not re.fullmatch(r"[a-z]{2}", country) or not ALIAS.fullmatch(alias) or environment != "prod":
        raise ValueError("Choose a Madrid office and a configured alias in prod.")


def observation(result, country, alias, organization, environment):
    validate_scope(country, alias, environment)
    if (not isinstance(result, dict) or set(result) != {
            "country", "environment", "source", "binding", "extract_date", "events"}
            or result["country"] != country or result["environment"] != environment or result["source"] != SERVICE
            or not isinstance(result["binding"], str) or not HEX.fullmatch(result["binding"])
            or not calendar_day(result["extract_date"]) or not isinstance(result["events"], list) or not result["events"]):
        raise ValueError("Core did not return a bound Madrid extract for the selected mark and office.")
    now = datetime.now(timezone.utc).isoformat()
    items = []
    seen = set()
    for event in result["events"]:
        if (not isinstance(event, dict) or set(event) not in (FIELDS, FIELDS | {"notified_on"})
                or not all(isinstance(value, str) for value in event.values())
                or not HEX.fullmatch(event["key"]) or event["code"] not in LABELS or event["key"] in seen
                or not all(calendar_day(event[key]) for key in ("recorded_on", "published_on"))
                or max(event["recorded_on"], event["published_on"]) > result["extract_date"]
                or "notified_on" in event and not calendar_day(event["notified_on"])):
            raise ValueError("The Madrid extract contains an invalid or repeated published action.")
        seen.add(event["key"])
        items.append({**event, "extract_date": result["extract_date"], "observed_at": now})
    return {"schema": 1, "service": SERVICE, "country": country, "environment": environment,
            "organization": organization, "case_binding": [alias, result["binding"]], "items": items}


def lookup(country, alias, organization, environment, port):
    validate_scope(country, alias, environment)
    query = urlencode({"country": country, "reference": alias, "watch": "1"})
    try:
        with closing(HTTPConnection("127.0.0.1", port, timeout=45)) as connection:
            connection.request("GET", "/api/provider-status?" + query)
            with connection.getresponse() as response:
                if response.status != 200:
                    raise ValueError("Local Core could not provide a bound Madrid extract.")
                raw = response.read(LIMIT + 1)
                if len(raw) > LIMIT:
                    raise ValueError("The Madrid result exceeded the file size limit.")
                body = json.loads(raw)
    except (HTTPException, OSError, UnicodeError, json.JSONDecodeError):
        raise ValueError("Could not read the Madrid result from local Core.") from None
    return observation(body, country, alias, organization, environment)


def has_archive(connection):
    return connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='madrid_case'").fetchone() is not None


def read_binding(connection):
    row = connection.execute("SELECT alias, binding FROM madrid_case WHERE id = 1").fetchone()
    if row is None:
        raise ValueError("The Madrid archive has no registration and office binding.")
    return list(row)


def archive(connection, scope, limit=None):
    query = ("SELECT key, code, recorded_on, published_on, notified_on, extract_date, observed_at FROM madrid_events"
             " ORDER BY observed_at DESC, published_on DESC, key DESC")
    rows = connection.execute(query, ()) if limit is None else connection.execute(query + " LIMIT ?", (limit,))
    items = [{key: value for key, value in dict(row).items() if value is not None} for row in rows]
    return {"schema": 1, "service": SERVICE, **scope, "case_binding": read_binding(connection), "items": items}


def save(connection, snapshot, new_context):
    alias, binding = snapshot["case_binding"]
    validate_scope(snapshot["country"], alias, snapshot["environment"])
    if not new_context and not has_archive(connection):
        raise ValueError("Use a separate database for Madrid and other country services.")
    connection.execute("CREATE TABLE IF NOT EXISTS madrid_case "
                       "(id INTEGER PRIMARY KEY CHECK(id = 1), alias TEXT NOT NULL, binding TEXT NOT NULL)")
    connection.execute("CREATE TABLE IF NOT EXISTS madrid_events "
                       "(key TEXT PRIMARY KEY, code TEXT NOT NULL, recorded_on TEXT NOT NULL, published_on TEXT NOT NULL, "
                       "notified_on TEXT, extract_date TEXT NOT NULL, observed_at TEXT NOT NULL)")
    connection.execute("INSERT OR IGNORE INTO madrid_case VALUES (1, ?, ?)", (alias, binding))
    if read_binding(connection) != [alias, binding]:
        raise ValueError("The Madrid archive belongs to another mark and office.")
    added = 0
    for item in snapshot["items"]:
        facts = tuple(item.get(key) for key in ("code", "recorded_on", "published_on", "notified_on"))
        previous = connection.execute("SELECT code, recorded_on, published_on, notified_on FROM madrid_events WHERE key = ?",
                                      (item["key"],)).fetchone()
        if previous is not None:
            if tuple(previous) != facts:
                raise ValueError("A published Madrid action conflicts with the original archived dates or code.")
            continue
        connection.execute("INSERT INTO madrid_events VALUES (?, ?, ?, ?, ?, ?, ?)",
                           (item["key"], *facts, item["extract_date"], item["observed_at"]))
        added += 1
    scope = {name: snapshot[name] for name in ("country", "organization", "environment")}
    return added, archive(connection, scope)
