"""Archive one demo invoice's matched daily changes and their first observation."""

from datetime import date, datetime, timezone
import re

from public_case_watch import fixed_alias


STATES = {"New", "Draft", "Sent", "Paid", "Mistake", "OverDue", "Archived", "Sending",
          "Deleted", "Approved", "Rejected", "Cancelled", "Storno", "Unknown"}
STAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,7})?(?:Z|[+-][0-9]{2}:[0-9]{2})?")


def invoice_snapshot(status, reference, organization, environment):
    binding, events, day = (status.get(key) for key in ("binding", "events", "change_date"))
    if (environment != "test" or status.get("environment") != "test" or status.get("country") != "rs"
            or status.get("kind") != "SEF sales invoice" or not fixed_alias(reference)
            or not isinstance(binding, str) or not re.fullmatch(r"[0-9a-f]{64}", binding)
            or not isinstance(events, list) or not isinstance(day, str) or date.fromisoformat(day).isoformat() != day):
        raise ValueError("Expected a matched SEF DEMO invoice and change date.")
    observed = datetime.now(timezone.utc).isoformat()
    items = {}
    for event in events:
        if not isinstance(event, dict):
            raise ValueError("Invalid SEF change.")
        key, state, stamp = (event.get(field) for field in ("key", "type", "timestamp"))
        if (not isinstance(key, str) or not re.fullmatch(r"[0-9a-f]{64}", key) or not isinstance(state, str)
                or state not in STATES or not isinstance(stamp, str) or not STAMP.fullmatch(stamp)
                or datetime.fromisoformat(stamp).date().isoformat() != day):
            raise ValueError("Invalid SEF change identity, state or date.")
        item = {"id": f"sef:{reference}:{key}", "subject": f"{reference} · {state} · {stamp}", "received_at": observed}
        if items.setdefault(key, item) != item:
            raise ValueError("Conflicting entries for the same SEF change.")
    return {"schema": 1, "country": "rs", "organization": organization, "environment": "test",
            "case_binding": (reference, binding), "items": list(items.values())}
