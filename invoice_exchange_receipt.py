"""Read one saved FBR, JoFotara or Nepal CBMS invoice exchange."""

from base64 import b64decode
import json
import re
from uuid import UUID

from bell import CBMS_BILL_OUTCOMES, POST_RECEIPT_ENVIRONMENTS


def unique_fields(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError("Ambiguous JSON field in receipt.")
        data[key] = value
    return data


def saved_exchange(raw, endpoint):
    archive = json.loads(raw, object_pairs_hook=unique_fields)
    log = archive.get("log") if isinstance(archive, dict) else None
    entries = log.get("entries") if isinstance(log, dict) else None
    if not isinstance(entries, list) or len(entries) != 1 or not isinstance(entries[0], dict):
        raise ValueError("Provide one HTTP archive entry from the original submission.")
    request, response = entries[0].get("request"), entries[0].get("response")
    if (not isinstance(request, dict) or request.get("method") != "POST" or request.get("url") != endpoint
            or not isinstance(response, dict) or response.get("status") != 200):
        raise ValueError("Expected a successful HTTP exchange for the specified submission operation.")
    content = response.get("content")
    if not isinstance(content, dict) or not isinstance(content.get("text"), str):
        raise ValueError("The saved exchange has no response body.")
    body = content["text"]
    if content.get("encoding") == "base64":
        body = b64decode(body, validate=True).decode("utf-8-sig")
    elif content.get("encoding") is not None:
        raise ValueError("Unsupported HTTP archive encoding.")
    return request, json.loads(body, object_pairs_hook=unique_fields)


def saved_post(raw, endpoint):
    _, receipt = saved_exchange(raw, endpoint)
    if not isinstance(receipt, dict):
        raise ValueError("Expected one JSON invoice response.")
    return receipt


def nepali_receipt(raw, expected, alias):
    request, code = saved_exchange(raw, "https://cbapi.ird.gov.np/api/bill")
    post = request.get("postData")
    if not isinstance(post, dict) or not isinstance(post.get("text"), str):
        raise ValueError("The saved bill report needs its paired JSON request.")
    media_type = post.get("mimeType", "application/json")
    if not isinstance(media_type, str) or media_type.partition(";")[0].strip().lower() != "application/json":
        raise ValueError("Expected a JSON bill report.")
    bill = json.loads(post["text"], object_pairs_hook=unique_fields)
    if not isinstance(bill, dict):
        raise ValueError("Expected one bill in the recorded request.")
    for field in ("seller_pan", "fiscal_year", "invoice_number"):
        value = expected.get(field)
        if (not isinstance(value, str) or not value.strip() or not value.isprintable()
                or value.casefold() == alias or bill.get(field) != value):
            raise ValueError("CBMS bill fields do not match the independent billing record.")
    if not re.fullmatch(r"[0-9]+", expected["seller_pan"]) or type(code) is not int:
        raise ValueError("Expected a seller PAN and an integer CBMS result.")
    outcome = {200: "bill-report-succeeded", 101: "bill-number-already-exists"}.get(code)
    if outcome is None:
        raise ValueError("Unsupported CBMS bill report outcome.")
    return outcome, CBMS_BILL_OUTCOMES[outcome]


def pakistani_receipt(raw, expected, alias, environment):
    if environment != POST_RECEIPT_ENVIRONMENTS["pk"]:
        raise ValueError("This route covers the FBR sandbox only.")
    invoice, count = expected.get("fbr_invoice_number"), expected.get("item_count")
    if (not isinstance(invoice, str) or not re.fullmatch(r"[A-Za-z0-9-]{1,80}", invoice)
            or invoice.lower() == alias or type(count) is not int or count < 1):
        raise ValueError("Configure the independently recorded FBR invoice number and original line count.")
    receipt = saved_post(raw, "https://gw.fbr.gov.pk/di_data/v1/di/postinvoicedata_sb")
    result = receipt.get("validationResponse")
    if (receipt.get("invoiceNumber") != invoice or not isinstance(result, dict)
            or result.get("statusCode") != "00" or result.get("status") != "Valid"
            or result.get("error") not in (None, "") or result.get("errorCode") not in (None, "")):
        raise ValueError("Expected a valid posting receipt for the configured FBR invoice.")
    items = result.get("invoiceStatuses")
    if not isinstance(items, list) or len(items) != count:
        raise ValueError("The FBR receipt does not cover the expected invoice lines.")
    remaining = {str(index) for index in range(1, count + 1)}
    for item in items:
        serial = item.get("itemSNo") if isinstance(item, dict) else None
        if (not isinstance(serial, str) or serial not in remaining
                or item.get("invoiceNo") != f"{invoice}-{serial}" or item.get("statusCode") != "00"
                or item.get("status") != "Valid" or item.get("errorCode") not in (None, "")
                or item.get("error") not in (None, "")):
            raise ValueError("An FBR line is invalid or belongs to another invoice.")
        remaining.remove(serial)
    return "invoice-number-issued", "FBR invoice number issued"


def jordanian_receipt(raw, expected, alias, environment):
    if environment != POST_RECEIPT_ENVIRONMENTS["jo"]:
        raise ValueError("This import recognizes the published JoFotara service only.")
    number, identifier = expected.get("invoice_number"), expected.get("invoice_uuid")
    parsed = UUID(identifier) if isinstance(identifier, str) else None
    if (not isinstance(number, str) or not number.strip() or not number.isprintable() or number.lower() == alias
            or parsed is None or not parsed.int or str(parsed) != identifier.lower() or identifier.lower() == alias):
        raise ValueError("Configure the invoice number and UUID from the original UBL invoice.")
    receipt = saved_post(raw, "https://backend.jofotara.gov.jo/core/invoices/")
    uuid_value = receipt.get("EINV_INV_UUID")
    if (receipt.get("EINV_NUM") != number or not isinstance(uuid_value, str)
            or uuid_value.lower() != identifier.lower()):
        raise ValueError("The JoFotara receipt belongs to another invoice.")
    result, qr = receipt.get("EINV_RESULTS"), receipt.get("EINV_QR")
    if (not isinstance(result, dict) or result.get("status") != "PASS" or result.get("ERRORS") != []
            or not isinstance(qr, str) or not qr):
        raise ValueError("Expected a passing JoFotara receipt with its QR.")
    try:
        b64decode(qr, validate=True)
    except ValueError:
        raise ValueError("The JoFotara receipt has no readable QR.") from None
    state = receipt.get("EINV_STATUS")
    if state == "SUBMITTED":
        return "invoice-submitted", "Invoice submitted to JoFotara"
    if state == "ALREADY_SUBMITTED":
        return "invoice-already-submitted", "Invoice previously submitted to JoFotara"
    raise ValueError("Unsupported JoFotara invoice outcome.")
