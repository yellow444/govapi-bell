"""Observe a selected active award in National Treasury's monthly eTenders JSON."""

import hashlib
import json
import re

LABEL = "Active award observed in South African National Treasury data"
CODE = "active-award-observed"
SOURCE = "https://data.etenders.gov.za/"
POLICY = "https://data.etenders.gov.za//Home/LearnMore"
LICENSE = "https://opendatacommons.org/licenses/pddl/1-0/"


def award_binding(raw, expected, alias, org, environment):
    from invoice_exchange_receipt import unique_fields

    ocid, award_id = expected.get("ocid"), expected.get("award_id")
    if (environment != "prod" or not isinstance(ocid, str) or not re.fullmatch(r"ocds-9t57fa-[0-9]{1,32}", ocid)
            or not isinstance(award_id, str) or not re.fullmatch(r"[0-9]{1,32}", award_id)
            or {alias.casefold(), org.casefold()} & {ocid.casefold(), award_id}):
        raise ValueError("Configure a Treasury process and award under separate local aliases.")
    package = json.loads(raw, object_pairs_hook=unique_fields)
    if (not isinstance(package, dict) or package.get("Version") != "1.1"
            or package.get("Publisher") != {"Name": "National Treasury (South Africa)", "Uri": SOURCE}
            or package.get("License") != LICENSE or package.get("PublicationPolicy") != POLICY
            or not isinstance(package.get("Releases"), list)):
        raise ValueError("Expected an original National Treasury monthly publication.")
    releases = [r for r in package["Releases"] if isinstance(r, dict) and r.get("ocid") == ocid]
    if len(releases) != 1 or releases[0].get("tag") != ["compiled"]:
        raise ValueError("The process must match one compiled release in this file.")
    awards = releases[0].get("awards")
    if not isinstance(awards, list) or any(not isinstance(a, dict) for a in awards):
        raise ValueError("The selected release lacks a valid award list.")
    selected = [a for a in awards if a.get("id") == award_id]
    if len(selected) != 1 or selected[0].get("status") != "active":
        raise ValueError("The selected award must be unique and active.")
    return hashlib.sha256(f"{ocid}|{award_id}".encode("ascii")).hexdigest()
