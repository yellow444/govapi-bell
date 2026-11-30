"""Safe public fields for one KIPRISPlus document observation."""

from datetime import date, datetime, timezone
import re

SOURCES = {"live": "KIPRISPlus API", "saved": "Retained KIPRISPlus XML", "example": "KIPRISPlus publisher example"}
LABELS = {"accepted": "Patent application accepted", "notice": "Examiner notice of reasons for refusal dispatched",
          "grant": "Decision to grant dispatched"}


def observation(value, environment):
    mode, code, day = value.split(".")
    if (mode not in SOURCES or code not in LABELS or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day)
            or date.fromisoformat(day).isoformat() != day or environment != ("demo" if mode == "example" else "prod")):
        raise ValueError("Invalid KIPRISPlus document observation.")
    return {"status": LABELS[code], "source": SOURCES[mode], "document_date": day}


def document_snapshot(status, reference, organization, environment):
    from public_case_watch import fixed_alias

    if (status.get("country") != "kr" or status.get("kind") != "KIPRISPlus patent document"
            or not fixed_alias(reference) or status.get("environment") != environment
            or not re.fullmatch(r"[a-f0-9]{64}", str(status.get("binding", "")))):
        raise ValueError("Select one matching KIPRISPlus document.")
    sources = {v: k for k, v in SOURCES.items()}
    labels = {v: k for k, v in LABELS.items()}
    try:
        value = f"{sources[status['source']]}.{labels[status['state']]}.{status['document_date']}"
    except (KeyError, TypeError):
        raise ValueError("Unrecognized KIPRISPlus source or document.") from None
    data = observation(value, environment)
    item = {"id": f"kipris:{reference}:{value}",
            "subject": f"{reference} · {data['status']} · {data['document_date']} · {data['source']}",
            "received_at": datetime.now(timezone.utc).isoformat()}
    return {"schema": 1, "country": "kr", "organization": organization, "environment": environment,
            "case_binding": (reference, status["binding"]), "items": [item]}
