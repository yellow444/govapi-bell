"""Prepare one redacted Bell observation from a supported operator receipt."""

import argparse
from datetime import date, datetime, timezone
import json
from pathlib import Path
import re
import sys
from xml.etree import ElementTree
from uuid import UUID

from bell import ORGANIZATION
from dutch_case_notice import case_notice
from fiscal_receipt import PROFILES as FISCAL_PROFILES, signed_event
from invoice_exchange_receipt import jordanian_receipt, nepali_receipt, pakistani_receipt
from ivorian_fne_receipt import ivorian_receipt
from south_african_procurement_award import CODE as ZA_CODE, LABEL as ZA_LABEL, award_binding
from spanish_face_receipt import spanish_receipt
from austrian_erv_receipt import erv_event
from mauritius_receipt import mauritian_receipt
from panama_receipt import panamanian_receipt
from procurement_award import BULK_AWARD_PACKAGE_LIMIT, award_event


LOCAL_ALIAS = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}")
ROS = "{http://www.ros.ie/schemas/customs/messageacknowledgement/v1}"
MAX_FILE_SIZE = 256 * 1024
UBL = {
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
}
AGD_STATES = {
    "AB": ("invoice-received", "Invoice received for validation"),
    "IP": ("invoice-processing", "Invoice processing"),
    "RE": ("invoice-rejected", "Invoice rejected"),
    "PD": ("invoice-paid", "Invoice reported paid"),
}


def local_text(path, limit=MAX_FILE_SIZE):
    if path.resolve().is_relative_to(Path(__file__).resolve().parent):
        raise ValueError("Keep raw receipts and mappings outside the Bell checkout.")
    with path.open("rb") as source:
        raw = source.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("The input exceeds this importer's size limit.")
    return raw.decode("utf-8-sig")


def receipt_xml(raw):
    if "<!DOCTYPE" in raw or "<!ENTITY" in raw or "\x00" in raw:
        raise ValueError("Unsupported receipt XML.")
    return ElementTree.fromstring(raw)


def irish_receipt(raw, expected, alias):
    tx = expected.get("transaction_id")
    if not isinstance(tx, str) or str(UUID(tx)) != tx.lower() or tx.lower() == alias:
        raise ValueError("Configure the original ROS transaction UUID.")
    root = receipt_xml(raw)
    ids = root.findall(ROS + "TransactionId")
    if root.tag != ROS + "MessageAcknowledgement" or len(ids) != 1 or (ids[0].text or "").lower() != tx.lower():
        raise ValueError("Expected one ROS acknowledgement for the configured transaction.")
    status = root.findall(ROS + "Status")
    if len(status) != 1:
        raise ValueError("The receipt has no single ROS status.")
    message = status[0].findall(ROS + "MessageStatus")
    transaction = status[0].findall(ROS + "TransactionIdStatus")
    if len(message) != 1 or len(transaction) > 1:
        raise ValueError("The receipt has an ambiguous ROS status.")
    state = message[0].text
    detail = transaction[0].text if transaction else None
    if state == "ACCEPTED" and detail in (None, "ACCEPTED"):
        return "submission-accepted", "Submission accepted for processing"
    if state == "ACCEPTED" and detail in ("ALREADY ACCEPTED", "ALREADY_ACCEPTED"):
        return "transaction-already-accepted", "Transaction previously accepted"
    if state == "REJECTED" and detail in (None, "ERROR", "EXPIRED", "INVALID"):
        return "submission-rejected", "Submission rejected"
    raise ValueError("The ROS receipt contains an unknown status combination.")


def icelandic_receipt(raw, expected, alias):
    owner = expected.get("owner_kennitala")
    document = expected.get("document_id")
    if (not isinstance(owner, str) or not re.fullmatch(r"[0-9]{10}", owner) or
            not isinstance(document, str) or not 1 <= len(document) <= 50 or
            alias in (document.lower(), owner)):
        raise ValueError("Configure the original document ID and owner kennitala under a separate alias.")
    entries = json.loads(raw)
    if not isinstance(entries, list) or len(entries) != 1 or not isinstance(entries[0], dict):
        raise ValueError("Provide a registration response containing exactly one result.")
    row = entries[0]
    if row.get("kennitala") != owner or row.get("documentId") != document:
        raise ValueError("The registration response belongs to a different document or owner.")
    if type(row.get("wantsPaper")) is not bool or type(row.get("success")) is not bool:
        raise ValueError("Expected a document registration response with its success and paper preference fields.")
    if row["success"]:
        return "reference-registered", "Document reference registered"
    return "registration-rejected", "Document registration rejected"


def single_ubl(parent, path):
    matches = parent.findall(path, UBL)
    if len(matches) != 1:
        raise ValueError("Expected one UBL element.")
    return matches[0]


def singapore_receipt(raw, expected, alias):
    root = receipt_xml(raw)
    if (root.tag != "{urn:oasis:names:specification:ubl:schema:xsd:ApplicationResponse-2}ApplicationResponse"
            or single_ubl(root, "cbc:CustomizationID").text != "urn:fdc:peppol.eu:poacc:trns:invoice_response:3"
            or single_ubl(root, "cbc:ProfileID").text != "urn:fdc:peppol.eu:poacc:bis:invoice_response:3"):
        raise ValueError("Expected a Peppol invoice response.")
    for party, key in (("cac:SenderParty", "buyer_endpoint"), ("cac:ReceiverParty", "supplier_endpoint")):
        endpoint = single_ubl(single_ubl(root, party), "cbc:EndpointID")
        scheme, value = endpoint.get("schemeID"), endpoint.text
        if (not scheme or not value or alias == value.lower()
                or expected.get(key) != f"{scheme}:{value}"):
            raise ValueError("Invoice response belongs to another participant.")
    response = single_ubl(root, "cac:DocumentResponse")
    document = single_ubl(response, "cac:DocumentReference")
    invoice = single_ubl(document, "cbc:ID").text
    issued = single_ubl(document, "cbc:IssueDate").text
    if (not invoice or invoice.lower() == alias or invoice != expected.get("invoice_number")
            or not issued or issued != expected.get("invoice_date") or date.fromisoformat(issued).isoformat() != issued
            or single_ubl(document, "cbc:DocumentTypeCode").text != "380"):
        raise ValueError("Invoice response belongs to another document.")
    code = single_ubl(single_ubl(response, "cac:Response"), "cbc:ResponseCode").text
    if code not in AGD_STATES:
        raise ValueError("Unknown government invoice response status.")
    return AGD_STATES[code]


PARSERS = {"ie": irish_receipt, "is": icelandic_receipt, "sg": singapore_receipt,
           "mu": mauritian_receipt, "pa": panamanian_receipt, "jo": jordanian_receipt, "pk": pakistani_receipt,
           "np": nepali_receipt, "ci": ivorian_receipt, "es": spanish_receipt}


def snapshot(config, alias, raw, trust_profile=None):
    if not isinstance(config, dict) or not LOCAL_ALIAS.fullmatch(alias):
        raise ValueError("Provide a local organization mapping and a short receipt alias.")
    country, org, env = (config.get(name) for name in ("country", "organization", "environment"))
    if ((country not in PARSERS and country not in FISCAL_PROFILES and country not in ("at", "do", "nl", "uy", "za", "zm")) or env not in ("test", "prod") or
            not isinstance(org, str) or not ORGANIZATION.fullmatch(org)):
        raise ValueError("Configure one organization alias, country and environment.")
    references = config.get("references")
    if not isinstance(references, dict) or not isinstance(references.get(alias), dict):
        raise ValueError("Unknown receipt alias in this mapping.")
    if country in FISCAL_PROFILES:
        item = signed_event(raw, references[alias], alias, country, env, trust_profile)
    elif country in ("do", "uy", "zm"):
        if trust_profile is not None or env != "prod":
            raise ValueError("Use a published procurement release and its prod profile.")
        if any(org.casefold() == str(references[alias].get(field, "")).casefold()
               for field in ("ocid", "award_id", "supplier_id", "supplier_identifier")):
            raise ValueError("Use a separate local organization alias for the award.")
        if country == "zm":
            from zambian_procurement_award import zambian_award_event

            item = zambian_award_event(raw, references[alias], alias, env)
        else:
            item = award_event(raw, references[alias], alias, env, country)
    elif country == "za":
        if trust_profile is not None:
            raise ValueError("Use an original public Treasury release.")
        binding = award_binding(raw, references[alias], alias, org, env)
        item = {"id": f"receipt:{alias}:{ZA_CODE}", "subject": f"{alias} · {ZA_LABEL}",
                "received_at": datetime.now(timezone.utc).isoformat()}
    elif country == "at":
        if any(org.casefold() == str(references[alias].get(field, "")).casefold()
               for field in ("sender_gln", "erv_code", "app_delivery_id", "zs_delivery_id")):
            raise ValueError("Use a local organization alias for this archive.")
        item = erv_event(raw, references[alias], alias, env, trust_profile)
    elif country == "nl":
        if trust_profile is not None:
            raise ValueError("Dutch notifications use the organization's existing trusted webhook.")
        item = case_notice(raw, references[alias], alias)
    else:
        if trust_profile is not None:
            raise ValueError("This country does not use a fiscalization signing profile.")
        if country in ("mu", "pa", "jo", "pk", "ci", "es"):
            code, label = PARSERS[country](raw, references[alias], alias, env)
        else:
            code, label = PARSERS[country](raw, references[alias], alias)
        item = {"id": f"receipt:{alias}:{code}", "subject": f"{alias} · {label}",
                "received_at": datetime.now(timezone.utc).isoformat()}
    result = {"schema": 1, "country": country, "organization": org, "environment": env, "items": [item]}
    if country == "za":
        result["case_binding"] = [alias, binding]
    if country == "np":
        if any(org.casefold() == references[alias][field].casefold()
               for field in ("seller_pan", "fiscal_year", "invoice_number")):
            raise ValueError("Use a separate organization alias for CBMS.")
        result["environment_source"] = "operator-declared"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True, help="External organization and receipt mapping.")
    parser.add_argument("--reference", required=True, help="Alias for a single operator-owned record.")
    parser.add_argument("--input", type=Path, required=True, help="Original single-operation XML or JSON response.")
    parser.add_argument("--trust-profile", type=Path, help="Independent external signer profile for Albania or Montenegro.")
    args = parser.parse_args()
    try:
        profile = json.loads(local_text(args.trust_profile)) if args.trust_profile else None
        config = json.loads(local_text(args.config))
        limit = BULK_AWARD_PACKAGE_LIMIT if isinstance(config, dict) and config.get("country") in ("uy", "za", "zm") else MAX_FILE_SIZE
        result = snapshot(config, args.reference, local_text(args.input, limit), profile)
    except (OSError, ValueError, RecursionError, ElementTree.ParseError):
        parser.exit(1, "Bell: could not match the local receipt and mapping to a supported operation.\n")
    print(json.dumps(result, ensure_ascii=True))


if __name__ == "__main__":
    main()
