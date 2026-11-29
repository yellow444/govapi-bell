"""Interpret a saved, single-invoice MRA transmission response from the operator's EBS."""

import json
from uuid import UUID


def mauritian_receipt(raw, expected, alias, environment):
    request = expected.get("request_id")
    invoice = expected.get("invoice_identifier")
    if any(not isinstance(value, str) or not value.strip() or not value.isprintable()
           or value.lower() == alias for value in (request, invoice)):
        raise ValueError("Configure the original MRA request and invoice identifiers under a separate alias.")
    receipt = json.loads(raw)
    environments = ("SANDBOX", "CONFORMANCE", "TEST") if environment == "test" else ("LIVE",)
    if (not isinstance(receipt, dict) or receipt.get("environment") not in environments
            or receipt.get("requestId") != request or not isinstance(receipt.get("responseId"), str)
            or not receipt["responseId"].strip()):
        raise ValueError("Expected the operator's transmission response in the configured environment.")
    entries = receipt.get("fiscalisedInvoices")
    if (not isinstance(entries, list) or len(entries) != 1 or not isinstance(entries[0], dict)
            or entries[0].get("invoiceIdentifier") != invoice):
        raise ValueError("The MRA receipt must identify exactly one configured invoice.")
    row = entries[0]
    outcome, transaction = receipt.get("status"), row.get("status")
    irn, qr = row.get("uuid"), row.get("qrCode")
    if outcome == "SUCCESS" and transaction == "SUCCESS" and isinstance(irn, str) and isinstance(qr, str):
        parsed = UUID(irn)
        if parsed.int and str(parsed) == irn.lower() and qr.strip():
            return "invoice-fiscalised", "Invoice fiscalised"
    if outcome in ("ERROR", "ERRORS", "HAS_ERRORS") and transaction == "ERROR" and irn in (None, "") and qr in (None, ""):
        return "invoice-fiscalisation-failed", "Invoice fiscalisation failed"
    raise ValueError("Unrecognized or inconsistent fiscalisation receipt.")
