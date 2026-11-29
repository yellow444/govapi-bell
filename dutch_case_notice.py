"""Match one saved VNG notification delivered to the organization's authorized webhook."""

from datetime import datetime, timezone
import hashlib
import json
from urllib.parse import urlsplit


def case_notice(raw, expected, alias):
    case = expected.get("case_url")
    if not isinstance(case, str):
        raise ValueError("Configure the original municipal case URL.")
    url = urlsplit(case)
    base, separator, identifier = url.path.rpartition("/zaken/")
    if (url.scheme != "https" or not url.hostname or url.username is not None or url.password is not None
            or url.query or url.fragment or not separator or not identifier or "/" in identifier
            or alias == identifier.lower()):
        raise ValueError("Use a local alias for a single HTTPS case record.")
    event = json.loads(raw)
    if (not isinstance(event, dict) or event.get("kanaal") != "zaken" or event.get("resource") != "status"
            or event.get("hoofdObject") != case or event.get("actie") != "create"
            or not isinstance(event.get("resourceUrl"), str) or not isinstance(event.get("aanmaakdatum"), str)):
        raise ValueError("Expected a status creation for the configured case.")
    status = urlsplit(event["resourceUrl"])
    prefix = base + "/statussen/"
    suffix = status.path.removeprefix(prefix)
    if (status.scheme != url.scheme or status.netloc != url.netloc or status.query or status.fragment
            or not status.path.startswith(prefix) or not suffix
            or any(part in ("", ".", "..") or not part.isascii() or not part.replace("-", "").isalnum()
                   for part in suffix.split("/"))):
        raise ValueError("Expected a status on the same trusted case service.")
    when = datetime.fromisoformat(event["aanmaakdatum"])
    if when.utcoffset() is None:
        raise ValueError("The Dutch notification requires a provider time zone.")
    stamp = when.astimezone(timezone.utc).isoformat()
    label = "Case status created"
    digest = hashlib.sha256(f"{alias}|{label}|{stamp}".encode()).hexdigest()
    return {"id": f"event:{alias}:{digest}", "subject": f"{alias} · {label}", "received_at": stamp}
