"""Match an award-stage decision and supplier from an original ZPPA monthly record package."""

import json
import re

from invoice_exchange_receipt import unique_fields
from procurement_award import dated_award_event


SOURCE = "https://www.zppa.org.zm/ocds/services/recordpackage/getrecordpackage/"
LICENSE = "https://www.zppa.org.zm/ocds-license"
POLICY = "https://www.zppa.org.zm/ocds-publication-policy"


def confirm_supplier(award, scheme, identifier):
    if award.get("status") != "active" or not isinstance(award.get("suppliers"), list):
        raise ValueError("The specified award is not active with a supplier list.")
    matches = 0
    for supplier in award["suppliers"]:
        identity = supplier.get("identifier") if isinstance(supplier, dict) else None
        if (not isinstance(identity, dict) or not isinstance(identity.get("scheme"), str)
                or not isinstance(identity.get("id"), str) or not identity["scheme"] or not identity["id"]):
            raise ValueError("A listed supplier lacks a registration scheme or identifier.")
        if identity["scheme"] == scheme and identity["id"] == identifier:
            matches += 1
    if matches != 1:
        raise ValueError("The registration scheme and identifier must match one supplier on the award.")


def matching_awards(release, award_id):
    awards = release.get("awards", [])
    if not isinstance(awards, list) or any(not isinstance(award, dict) for award in awards):
        raise ValueError("Invalid ZPPA award list.")
    matched = [award for award in awards if award.get("id") == award_id]
    if len(matched) > 1:
        raise ValueError("Duplicate ZPPA award ID within a release.")
    return matched


def zambian_award_event(raw, expected, alias, environment):
    ocid, award_id, scheme, identifier = (expected.get(k) for k in
                                          ("ocid", "award_id", "supplier_scheme", "supplier_identifier"))
    if (environment != "prod" or any(not isinstance(v, str) or not 1 <= len(v) <= 200
                                     or v != v.strip() or not v.isprintable() or v.casefold() == alias
                                     for v in (ocid, award_id, scheme, identifier))
            or not re.fullmatch(r"ocds-23g63a01-[0-9]+", ocid)):
        raise ValueError("Configure the public process, award and supplier registration tuple under a local alias.")
    data = json.loads(raw, object_pairs_hook=unique_fields)
    publisher = data.get("publisher") if isinstance(data, dict) else None
    if (not isinstance(publisher, dict) or publisher.get("name") != "Zambia Public Procurement Authority"
            or data.get("license") != LICENSE or data.get("publicationPolicy") != POLICY
            or not isinstance(data.get("uri"), str)
            or not re.fullmatch(re.escape(SOURCE) + r"[0-9]{4}/(?:[1-9]|1[0-2])", data["uri"])
            or not isinstance(data.get("records"), list)):
        raise ValueError("Expected an original monthly ZPPA record package.")
    records = [r for r in data["records"] if isinstance(r, dict) and r.get("ocid") == ocid]
    if len(records) != 1:
        raise ValueError("The selected process is missing or duplicated in this package.")
    compiled = records[0].get("compiledRelease")
    if (not isinstance(compiled, dict) or compiled.get("ocid") != ocid or compiled.get("tag") != ["compiled"]
            or not isinstance(records[0].get("releases"), list)):
        raise ValueError("The ZPPA record lacks its matching compiled release or history.")
    current = matching_awards(compiled, award_id)
    if len(current) != 1:
        raise ValueError("The selected award is missing from the compiled record.")
    confirm_supplier(current[0], scheme, identifier)

    # ZPPA can report a different timestamp for the same award in the compiled view.
    # Archive the date of the actual award-stage release, after corroborating its identity above.
    historical = []
    for release in records[0]["releases"]:
        if not isinstance(release, dict) or release.get("ocid") != ocid or not isinstance(release.get("tag"), list):
            raise ValueError("Invalid ZPPA release history for this process.")
        if any(tag in ("award", "awardUpdate") for tag in release["tag"]):
            historical.extend(matching_awards(release, award_id))
    if len(historical) != 1:
        raise ValueError("Expected exactly one explicit award-stage decision for the selected award.")
    confirm_supplier(historical[0], scheme, identifier)
    return dated_award_event(alias, historical[0].get("date"))
