"""Observe eTenders identifiers or a selected active award in Treasury monthly JSON."""

from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
import re

LABEL = "Active award observed in South African National Treasury data"
CODE = "active-award-observed"
SOURCE = "https://data.etenders.gov.za/"
POLICY = "https://data.etenders.gov.za//Home/LearnMore"
LICENSE = "https://opendatacommons.org/licenses/pddl/1-0/"
SERVICE = "za-etenders-monthly"
ATTRIBUTION = {"service": SERVICE, "source": "National Treasury (South Africa)",
               "source_url": SOURCE + "Home/ReleasesFiles"}


def releases(raw, **options):
    from invoice_exchange_receipt import unique_fields

    package = json.loads(raw, object_pairs_hook=unique_fields, **options)
    if (not isinstance(package, dict) or package.get("Version") != "1.1"
            or package.get("Publisher") != {"Name": ATTRIBUTION["source"], "Uri": SOURCE}
            or package.get("License") != LICENSE or package.get("PublicationPolicy") != POLICY
            or not isinstance(package.get("Releases"), list)):
        raise ValueError("Expected an original National Treasury monthly publication.")
    return package["Releases"]


def contract_date(value):
    if value in (None, "0001-01-01T00:00:00Z"):
        return None
    if not isinstance(value, str) or "T" not in value or datetime.fromisoformat(value).tzinfo is None:
        raise ValueError("Invalid Treasury contract date.")
    return value


def contract_state(contract):
    if not isinstance(contract, dict) or not all(
            isinstance(contract.get(k), str) and re.fullmatch(r"[0-9]{1,32}", contract[k])
            for k in ("id", "awardID")):
        raise ValueError("Expected Treasury contract and award IDs.")
    status = contract.get("status")
    if not isinstance(status, str) or not re.fullmatch(r"[a-zA-Z]{1,32}", status):
        raise ValueError("Invalid Treasury contract status.")
    value, period = contract.get("value", {}), contract.get("period", {})
    if not isinstance(value, dict) or not isinstance(period, dict):
        raise ValueError("Invalid Treasury contract value or period.")
    amount, currency = value.get("amount"), value.get("currency")
    if currency is not None and (not isinstance(currency, str) or not re.fullmatch("[A-Z]{3}", currency)):
        raise ValueError("Invalid Treasury contract currency.")
    if amount is not None:
        if not isinstance(amount, Decimal) or not amount.is_finite() or amount < 0 or currency is None:
            raise ValueError("Invalid Treasury contract amount.")
        amount = str(amount)
    return {"award": contract["awardID"], "status": status, "amount": amount, "currency": currency,
            "signed": contract_date(contract.get("dateSigned")), "start": contract_date(period.get("startDate")),
            "end": contract_date(period.get("endDate")), "maximum end": contract_date(period.get("maxExtentDate"))}


def changes(old, state):
    changed = [field for field in state if state[field] != old[field]]
    if "amount" in changed and state["amount"] is not None and old["amount"] is not None:
        if Decimal(state["amount"]) == Decimal(old["amount"]):
            changed.remove("amount")
    return changed


def contract_events(connection, snapshot):
    connection.execute("CREATE TABLE IF NOT EXISTS za_contracts "
                       "(id TEXT PRIMARY KEY, revision INTEGER NOT NULL, state TEXT NOT NULL)")
    for key, state in snapshot["contracts"].items():
        previous = connection.execute("SELECT revision, state FROM za_contracts WHERE id = ?", (key,)).fetchone()
        revision = 1
        if previous:
            changed = changes(json.loads(previous["state"]), state)
            if not changed:
                continue
            revision = previous["revision"] + 1
            label = "changed " + ", ".join(changed)
        else:
            label = "first observed"
        connection.execute("INSERT OR REPLACE INTO za_contracts VALUES (?, ?, ?)", (key, revision, json.dumps(state)))
        _, _, ocid, number = key.split(":")
        details = " · ".join(f"{field} {value if value is not None else 'unpublished'}" for field, value in state.items())
        subject = f"Contract {number} for procurement {ocid.rsplit('-', 1)[1]} {label} · {details}"
        yield f"{key}:{revision}", subject, snapshot["items"][0]["received_at"]


def monthly_snapshot(path, organization):
    with path.open("rb") as stream:
        raw = stream.read(64 * 1024 * 1024 + 1)
    if len(raw) > 64 * 1024 * 1024:
        raise ValueError("The monthly file exceeds 64 MiB.")
    observed = datetime.now(timezone.utc).isoformat()
    events = {}
    contracts = {}
    for row in releases(raw, parse_int=Decimal, parse_float=Decimal):
        if not isinstance(row, dict) or row.get("tag") != ["compiled"]:
            raise ValueError("Expected compiled eTenders releases.")
        tender = row.get("tender")
        number = tender.get("id") if isinstance(tender, dict) else None
        ocid = row.get("ocid")
        if (not isinstance(number, str) or not re.fullmatch(r"[0-9]{1,32}", number)
                or ocid != f"ocds-9t57fa-{number}"):
            raise ValueError("The procurement ID must match its Treasury OCID.")
        events[f"za:tender:{ocid}"] = f"Procurement {number} first observed"
        awards = row.get("awards", [])
        if not isinstance(awards, list):
            raise ValueError("Expected an eTenders award list.")
        for award in awards:
            award_id = award.get("id") if isinstance(award, dict) else None
            if not isinstance(award_id, str) or not re.fullmatch(r"[0-9]{1,32}", award_id):
                raise ValueError("Expected a Treasury award ID.")
            events[f"za:award:{ocid}:{award_id}"] = f"Award {award_id} for procurement {number} first observed"
        entries = row.get("contracts", [])
        if not isinstance(entries, list):
            raise ValueError("Expected an eTenders contract list.")
        for contract in entries:
            state = contract_state(contract)
            key = f"za:contract:{ocid}:{contract['id']}"
            if key in contracts and changes(contracts[key], state):
                raise ValueError("Conflicting observations for this Treasury contract ID.")
            contracts[key] = state
    if not events:
        raise ValueError("No eTenders procurements in the monthly file.")
    return {"country": "za", "organization": organization, "environment": "prod", "service": SERVICE,
            "contracts": contracts,
            "items": [{"id": key, "subject": subject, "received_at": observed} for key, subject in events.items()]}


def has_archive(connection):
    return connection.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'za_monthly'").fetchone()


LIVE = "za-etenders-live"
LIVE_URL = "https://ocds-api.etenders.gov.za/api/OCDSReleases/release/"


def live_snapshot(status, alias, organization):
    ocid = status.get("ocid")
    if (status.get("country") != "za" or status.get("environment") != "prod"
            or not isinstance(ocid, str) or not re.fullmatch(r"ocds-9t57fa-[0-9]{1,32}", ocid)
            or not isinstance(status.get("awards"), list)):
        raise ValueError("Invalid Treasury API observation.")
    awards = {}
    for award in status["awards"]:
        number = award.get("id") if isinstance(award, dict) else None
        if (not isinstance(number, str) or not re.fullmatch(r"[0-9]{1,32}", number)
                or number in awards or not isinstance(award.get("suppliers"), list)):
            raise ValueError("Invalid Treasury award.")
        ids = set()
        for supplier in award["suppliers"]:
            key = supplier.get("id") if isinstance(supplier, dict) else None
            if not isinstance(key, str) or not re.fullmatch(r"[0-9]{1,32}", key) or key in ids:
                raise ValueError("Invalid Treasury supplier.")
            ids.add(key)
        awards[number] = sorted(ids)
    return {"schema": 1, "country": "za", "organization": organization, "environment": "prod",
            "service": LIVE, "alias": alias, "ocid": ocid, "suppliers": awards, "items": [],
            "observed": datetime.now(timezone.utc).isoformat()}


def live_feed(connection, feed):
    binding = connection.execute("SELECT alias, ocid FROM za_live").fetchone()
    return {**feed, "service": LIVE, "alias": binding["alias"], "ocid": binding["ocid"],
            "source": ATTRIBUTION["source"], "source_url": LIVE_URL + binding["ocid"]}


def save_live(connection, snapshot, new_context):
    alias, ocid = snapshot["alias"], snapshot["ocid"]
    if new_context:
        connection.execute("CREATE TABLE za_live (alias TEXT NOT NULL, ocid TEXT NOT NULL)")
        connection.execute("INSERT INTO za_live VALUES (?, ?)", (alias, ocid))
        connection.execute("CREATE TABLE za_suppliers (award TEXT PRIMARY KEY, revision INTEGER, ids TEXT)")
    if tuple(connection.execute("SELECT alias, ocid FROM za_live").fetchone()) != (alias, ocid):
        raise ValueError("Use a separate archive for each Treasury OCID and alias.")
    added = 0
    for award, ids in snapshot["suppliers"].items():
        old = connection.execute("SELECT revision, ids FROM za_suppliers WHERE award = ?", (award,)).fetchone()
        if old and json.loads(old["ids"]) == ids:
            continue
        revision = old["revision"] + 1 if old else 1
        connection.execute("INSERT OR REPLACE INTO za_suppliers VALUES (?, ?, ?)", (award, revision, json.dumps(ids)))
        key = f"za-suppliers:{alias}:{award}:{revision}"
        label = "suppliers changed" if old else "first observed"
        subject = f"{alias} · Award {award} · {label} · " + (", ".join(ids) or "No suppliers published")
        connection.execute("INSERT INTO messages VALUES (?, ?, ?)", (key, subject, snapshot["observed"]))
        added += 1
    rows = connection.execute("SELECT * FROM messages ORDER BY received_at DESC, id")
    feed = {key: snapshot[key] for key in ("schema", "country", "environment", "organization")}
    return added, live_feed(connection, {**feed, "items": [dict(row) for row in rows]})


def award_binding(raw, expected, alias, org, environment):
    ocid, award_id = expected.get("ocid"), expected.get("award_id")
    if (environment != "prod" or not isinstance(ocid, str) or not re.fullmatch(r"ocds-9t57fa-[0-9]{1,32}", ocid)
            or not isinstance(award_id, str) or not re.fullmatch(r"[0-9]{1,32}", award_id)
            or {alias.casefold(), org.casefold()} & {ocid.casefold(), award_id}):
        raise ValueError("Configure a Treasury process and award under separate local aliases.")
    matches = [r for r in releases(raw) if isinstance(r, dict) and r.get("ocid") == ocid]
    if len(matches) != 1 or matches[0].get("tag") != ["compiled"]:
        raise ValueError("The process must match one compiled release in this file.")
    awards = matches[0].get("awards")
    if not isinstance(awards, list) or any(not isinstance(a, dict) for a in awards):
        raise ValueError("The selected release lacks a valid award list.")
    selected = [a for a in awards if a.get("id") == award_id]
    if len(selected) != 1 or selected[0].get("status") != "active":
        raise ValueError("The selected award must be unique and active.")
    return hashlib.sha256(f"{ocid}|{award_id}".encode("ascii")).hexdigest()
