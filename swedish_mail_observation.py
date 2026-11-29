"""Project the first local observation of a Swedish digital mail TEST status."""

from datetime import datetime, timezone


KIND = "Mina meddelanden distribution"
OUTCOMES = {"Distribution pending": "distribution-pending", "Delivered to mailbox operator": "mailbox-delivered",
            "Digital delivery failed": "delivery-failed"}


def distribution_observation(status, alias, organization, environment):
    if (environment != "test" or status.get("environment") != "test" or status.get("kind") != KIND
            or status.get("state") not in OUTCOMES or status.get("events") != []):
        raise ValueError("Expected one digital mail distribution status from the Swedish TEST adapter.")
    state = status["state"]
    item = {"id": f"receipt:{alias}:{OUTCOMES[state]}", "subject": f"{alias} · {state}",
            "received_at": datetime.now(timezone.utc).isoformat()}
    return {"schema": 1, "country": "se", "organization": organization, "environment": environment, "items": [item]}
