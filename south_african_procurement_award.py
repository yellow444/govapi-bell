"""Observe eTenders identifiers or a selected active award in Treasury monthly JSON."""

from datetime import datetime, timezone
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


def releases(raw):
    from invoice_exchange_receipt import unique_fields

    package = json.loads(raw, object_pairs_hook=unique_fields)
    if (not isinstance(package, dict) or package.get("Version") != "1.1"
            or package.get("Publisher") != {"Name": ATTRIBUTION["source"], "Uri": SOURCE}
            or package.get("License") != LICENSE or package.get("PublicationPolicy") != POLICY
            or not isinstance(package.get("Releases"), list)):
        raise ValueError("Expected an original National Treasury monthly publication.")
    return package["Releases"]


def monthly_snapshot(path, organization):
    with path.open("rb") as stream:
        raw = stream.read(64 * 1024 * 1024 + 1)
    if len(raw) > 64 * 1024 * 1024:
        raise ValueError("The monthly file exceeds 64 MiB.")
    observed = datetime.now(timezone.utc).isoformat()
    events = {}
    for row in releases(raw):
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
    if not events:
        raise ValueError("No eTenders procurements in the monthly file.")
    return {"country": "za", "organization": organization, "environment": "prod", "service": SERVICE,
            "items": [{"id": key, "subject": subject, "received_at": observed} for key, subject in events.items()]}


def has_archive(connection):
    return connection.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'za_monthly'").fetchone()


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
