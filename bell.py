"""Archive authorized notification snapshots or Notify delivery observations."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
from http.client import HTTPConnection, HTTPException
import json
from pathlib import Path
import re
import sqlite3
import sys
from tempfile import NamedTemporaryFile
from urllib.parse import urlencode


ORGANIZATION = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")


def provider_snapshot(country, reference, organization, environment, port):
    query = urlencode({"country": country, "reference": reference})
    connection = HTTPConnection("127.0.0.1", port, timeout=20)
    try:
        connection.request("GET", "/api/provider-status?" + query, headers={"Accept": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError(f"Core returned HTTP {response.status}. Check the local alias and provider access.")
        limit = 256 * 1024
        body = response.read(limit + 1)
        if len(body) > limit:
            raise ValueError("The Core response exceeded the size limit.")
        status = json.loads(body)
    except (OSError, HTTPException, UnicodeError, json.JSONDecodeError):
        raise ValueError("Could not read delivery status from local Core.") from None
    finally:
        connection.close()
    if not isinstance(status, dict):
        raise ValueError("Expected a provider status from Core.")
    if country in ("gb", "ca"):
        state = status.get("state")
        if (status.get("kind") != "delivery" or not isinstance(state, str)
                or not re.fullmatch(r"[a-z][a-z-]{0,39}", state)):
            raise ValueError("Core returned an invalid Notify delivery status.")
        items = [{"id": f"notify:{reference}:{state}", "subject": f"Notify delivery · {reference} · {state}",
                  "received_at": datetime.now(timezone.utc).isoformat()}]
    else:
        if country == "sk" and (status.get("kind") != "eDesk delivery notice"
                                or status.get("environment") != "test" or environment != "test"):
            raise ValueError("Use an eDesk notice from the configured Slovak FIX gateway.")
        if not isinstance(status.get("events"), list):
            raise ValueError("Core returned an invalid milestone list.")
        items = []
        for event in status["events"]:
            if not isinstance(event, dict) or not isinstance(event.get("timestamp"), str):
                raise ValueError("The provider event has no timestamp.")
            label = event.get("type")
            if country == "sk" and label != "Delivery notice received":
                raise ValueError("Unknown Slovak delivery notice milestone.")
            if not isinstance(label, str) or not re.fullmatch(r"[A-Za-z][A-Za-z :\-]{0,79}", label):
                raise ValueError("The provider event has an invalid label.")
            when = datetime.fromisoformat(event["timestamp"])
            if when.utcoffset() is None:
                raise ValueError("The provider event requires a time zone.")
            stamp = when.astimezone(timezone.utc).isoformat()
            digest = hashlib.sha256(f"{reference}|{label}|{stamp}".encode()).hexdigest()
            items.append({"id": f"event:{reference}:{digest}", "subject": f"{reference} · {label}",
                          "received_at": stamp})
    return {"schema": 1, "country": country, "organization": organization,
            "environment": environment, "items": items}


def read_snapshot(path):
    raw = sys.stdin.buffer.read() if path == "-" else Path(path).read_bytes()
    data = json.loads(raw.decode("utf-8-sig"))
    try:
        country, organization, environment = (data[key] for key in ("country", "organization", "environment"))
        if (type(data["schema"]) is not int or data["schema"] != 1 or
                not re.fullmatch(r"[a-z]{2}", country) or
                not ORGANIZATION.fullmatch(organization) or
                environment not in ("demo", "test", "prod") or not isinstance(data["items"], list)):
            raise ValueError("Invalid snapshot context.")
        for item in data["items"]:
            if any(not isinstance(item[key], str) or not item[key].strip()
                   for key in ("id", "subject", "received_at")):
                raise ValueError("Each item requires id, subject and received_at.")
            if datetime.fromisoformat(item["received_at"]).tzinfo is None:
                raise ValueError("received_at requires a time zone.")
    except (KeyError, TypeError) as error:
        raise ValueError("Invalid snapshot document.") from error
    return data


def ingest(db, snapshot):
    scope = tuple(snapshot[key] for key in ("country", "organization", "environment"))
    items = [(item["id"], item["subject"], item["received_at"]) for item in snapshot["items"]]
    with closing(sqlite3.connect(db, isolation_level=None)) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("BEGIN IMMEDIATE")
        connection.execute("CREATE TABLE IF NOT EXISTS context (id INTEGER PRIMARY KEY CHECK(id = 1), country, organization, environment)")
        connection.execute("CREATE TABLE IF NOT EXISTS messages (id TEXT PRIMARY KEY, subject TEXT NOT NULL, received_at TEXT NOT NULL)")
        connection.execute("INSERT OR IGNORE INTO context VALUES (1, ?, ?, ?)", scope)
        stored = connection.execute("SELECT country, organization, environment FROM context").fetchone()
        if tuple(stored) != scope:
            raise ValueError("The archive belongs to a different country, organization or environment.")
        count_before = connection.total_changes
        connection.executemany("INSERT OR IGNORE INTO messages VALUES (?, ?, ?)", items)
        added = connection.total_changes - count_before
        rows = [dict(row) for row in connection.execute("SELECT * FROM messages ORDER BY received_at DESC, id")]
        connection.commit()
    return added, {
        "schema": 1, "country": scope[0], "organization": scope[1],
        "environment": scope[2], "items": rows,
    }


def read_archive(db, limit):
    with closing(sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)) as connection:
        connection.row_factory = sqlite3.Row
        scope = connection.execute(
            "SELECT country, organization, environment FROM context WHERE id = 1"
        ).fetchone()
        if scope is None:
            raise ValueError("The archive has no organization context.")
        rows = connection.execute(
            "SELECT id, subject, received_at FROM messages ORDER BY received_at DESC, id LIMIT ?", (limit,),
        ).fetchall()
        return {"schema": 1, **dict(scope), "items": [dict(row) for row in rows]}


def export(output, snapshot):
    with NamedTemporaryFile(dir=output.parent, mode="w", encoding="utf-8", delete=False) as temporary:
        path = Path(temporary.name)
        json.dump(snapshot, temporary, ensure_ascii=False, indent=2)
    try:
        path.replace(output)
    finally:
        path.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--input", help="Snapshot path or - for stdin.")
    mode.add_argument("--read", action="store_true", help="Read recent messages from an existing archive.")
    mode.add_argument("--notify", choices=("gb", "ca"), help="Observe one Notify delivery status through local Core.")
    mode.add_argument("--provider-events", choices=("fr", "cz", "fi", "sk"),
                      help="Archive dated milestones for an authorized record through local Core.")
    parser.add_argument("--reference", help="Local Core alias for the record.")
    parser.add_argument("--organization", help="Local organization alias.")
    parser.add_argument("--environment", choices=("test", "prod"), help="Environment of the configured provider.")
    parser.add_argument("--core-port", type=int, help="Local Core HTTP port (default: 8765).")
    parser.add_argument("--output", required=True, help="Archive path or - for stdout.")
    parser.add_argument("--limit", type=int, help="Number of messages for --read (default: 25).")
    args = parser.parse_args()
    country = args.notify or args.provider_events
    if country:
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,31}", args.reference or ""):
            parser.error("A provider lookup requires a valid local --reference alias.")
        if not ORGANIZATION.fullmatch(args.organization or "") or not args.environment:
            parser.error("A provider lookup requires a local --organization alias and --environment.")
        if args.provider_events and args.environment != ("prod" if country == "fr" else "test"):
            parser.error("Use prod for the French endpoint and test for Czech ISDS, Finnish QA or Slovak FIX.")
        if args.core_port is not None and not 1 <= args.core_port <= 65535:
            parser.error("--core-port must be between 1 and 65535.")
    elif any(value is not None for value in (args.reference, args.organization, args.environment, args.core_port)):
        parser.error("Provider options require --notify or --provider-events.")
    if args.limit is not None and (not args.read or not 1 <= args.limit <= 100):
        parser.error("--limit must be between 1 and 100 and requires --read.")
    paths = [args.db.resolve(), *(Path(p).resolve() for p in (args.input, args.output) if p not in (None, "-"))]
    if len(set(paths)) != len(paths):
        parser.error("Database, source and export must have different paths.")
    try:
        if args.read:
            snapshot = read_archive(args.db, args.limit or 25)
        else:
            if country:
                source = provider_snapshot(country, args.reference, args.organization,
                                           args.environment, args.core_port or 8765)
            else:
                source = read_snapshot(args.input)
            added, snapshot = ingest(args.db, source)
        if args.output == "-":
            print(json.dumps(snapshot, ensure_ascii=True))
        else:
            export(Path(args.output), snapshot)
    except (OSError, OverflowError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"Bell: {error}\n")
    if not args.read:
        print(f"Bell: added {added}, total {len(snapshot['items'])}",
              file=sys.stderr if args.output == "-" else sys.stdout)


if __name__ == "__main__":
    main()
