"""Match one named supplier to an active award in a saved DGCP OCDS package."""

from datetime import datetime, timezone
import hashlib
import json
import re

from invoice_exchange_receipt import unique_fields


LABEL = "Supplier listed on active procurement award"
SOURCE = "https://datosabiertos.dgcp.gob.do/api-dgcp/v1/"


def award_event(raw, expected, alias, environment):
    if environment != "prod":
        raise ValueError("DGCP open data covers published awards only.")
    ocid, award_id, supplier = (expected.get(k) for k in ("ocid", "award_id", "supplier_id"))
    if (any(not isinstance(v, str) or not v.isprintable() or not v.strip() or len(v) > 200
            or alias == v.casefold() for v in (ocid, award_id, supplier))
            or not ocid.startswith("ocds-6550wx-") or not re.fullmatch(r"DO-RPE-[0-9]+", supplier)):
        raise ValueError("Configure the DGCP process, award and RPE supplier under a separate alias.")
    data = json.loads(raw, object_pairs_hook=unique_fields)
    if (not isinstance(data, dict) or data.get("uri") != SOURCE or data.get("version") != "1.1"
            or not isinstance(data.get("releases"), list) or len(data["releases"]) != 1):
        raise ValueError("Expected one DGCP OCDS 1.1 release package.")
    release = data["releases"][0]
    if (not isinstance(release, dict) or release.get("ocid") != ocid or not isinstance(release.get("tag"), list)
            or not any(tag in ("award", "awardUpdate") for tag in release["tag"]) or not isinstance(release.get("awards"), list)):
        raise ValueError("The release does not describe awards for the configured process.")
    matches = [row for row in release["awards"] if isinstance(row, dict)
               and type(row.get("id")) in (str, int) and str(row["id"]) == award_id]
    if len(matches) != 1 or matches[0].get("status") != "active":
        raise ValueError("The specified award is missing, duplicated or no longer active in this release.")
    award = matches[0]
    suppliers = award.get("suppliers")
    if (not isinstance(suppliers, list) or not all(isinstance(s, dict) and isinstance(s.get("id"), str) for s in suppliers)
            or sum(s["id"] == supplier for s in suppliers) != 1):
        raise ValueError("The award does not list the selected supplier exactly once.")
    date = award.get("date")
    if not isinstance(date, str) or not re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|[+-](?:(?:0[0-9]|1[0-3]):[0-5][0-9]|14:00))", date):
        raise ValueError("Expected the award date with a UTC offset.")
    try:
        stamp = datetime.fromisoformat(date).astimezone(timezone.utc).isoformat()
    except (ValueError, OverflowError):
        raise ValueError("Invalid published award date.") from None
    digest = hashlib.sha256(f"{alias}|{LABEL}|{stamp}".encode()).hexdigest()
    return {"id": f"event:{alias}:{digest}", "subject": f"{alias} · {LABEL}", "received_at": stamp}
