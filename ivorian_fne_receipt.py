"""Match one saved DGI FNE TEST sales certification to the issued invoice."""

import json
import re
from uuid import UUID

from invoice_exchange_receipt import saved_post, unique_fields


TEST_ORIGIN = "http://54.247.95.108"


def ivorian_receipt(raw, expected, alias, environment):
    if environment != "test":
        raise ValueError("This import covers DGI's published TEST service.")
    taxpayer, number, qr = (expected.get(k) for k in ("seller_ncc", "fne_reference", "verification_uuid"))
    identifier = UUID(qr) if isinstance(qr, str) else None
    if (not isinstance(taxpayer, str) or not re.fullmatch(r"[A-Za-z0-9]{1,64}", taxpayer)
            or not isinstance(number, str) or not re.fullmatch(r"[A-Za-z0-9-]{1,96}", number)
            or identifier is None or str(identifier) != qr or not identifier.int
            or alias.lower() in {taxpayer.lower(), number.lower(), qr}):
        raise ValueError("Use the seller NCC, FNE reference and QR identifier from the issued TEST invoice.")
    receipt = saved_post(raw, TEST_ORIGIN + "/ws/external/invoices/sign")
    # Sales and agricultural purchases share the same URL and example response type.
    request = json.loads(raw, object_pairs_hook=unique_fields)["log"]["entries"][0]["request"]
    post = request.get("postData")
    if not isinstance(post, dict) or not isinstance(post.get("text"), str):
        raise ValueError("The archived request must retain the invoice type.")
    original = json.loads(post["text"], object_pairs_hook=unique_fields)
    if not isinstance(original, dict) or original.get("invoiceType") != "sale":
        raise ValueError("Expected the original FNE sales certification request.")
    invoice = receipt.get("invoice")
    if (receipt.get("ncc") != taxpayer or receipt.get("reference") != number
            or receipt.get("token") != TEST_ORIGIN + "/fr/verification/" + qr
            or not isinstance(invoice, dict) or invoice.get("reference") != number or invoice.get("token") != qr
            or invoice.get("type") != "invoice" or invoice.get("subtype") != "normal"
            or receipt.get("error") or receipt.get("errors") or receipt.get("statusCode") not in (None, 200)):
        raise ValueError("FNE did not return the certification matching the issued sales invoice.")
    return "sales-invoice-certified", "FNE sales invoice certification recorded"
