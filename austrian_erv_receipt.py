"""Read one ZUSEMSG 2.4 ERV confirmation signed by a pinned delivery system."""

from base64 import b64decode
from datetime import datetime, timezone
import hashlib
import re

from fiscal_receipt import DS, one, pinned_certificate


MSG = "{http://reference.e-government.gv.at/namespace/zustellung/msg/phase2/20181206#}"
PERSON = "{http://reference.e-government.gv.at/namespace/persondata/phase2/20181206#}"
XADES = "{http://uri.etsi.org/01903/v1.3.2#}"
SOAP = "{http://www.w3.org/2003/05/soap-envelope}"
LABEL = "ERV delivery confirmed"
ENVELOPED = "http://www.w3.org/2000/09/xmldsig#enveloped-signature"
C14N = {"http://www.w3.org/2001/10/xml-exc-c14n#", "http://www.w3.org/TR/2001/REC-xml-c14n-20010315",
        "http://www.w3.org/2006/12/xml-c14n11"}


def timestamp(text):
    if not isinstance(text, str) or not re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?(?:Z|[+-][0-9]{2}:[0-9]{2})", text):
        raise ValueError("Expected a signed timestamp with a time zone.")
    return datetime.fromisoformat(text).astimezone(timezone.utc)


def verified_receipt(raw, cert):
    from cryptography.hazmat.primitives import serialization
    from lxml import etree
    from signxml import DigestAlgorithm, SignatureMethod
    from signxml.exceptions import SignXMLException
    from signxml.xades import XAdESSignatureConfiguration, XAdESVerifier

    if "<!DOCTYPE" in raw or "<!ENTITY" in raw or "\x00" in raw:
        raise ValueError("Unsupported delivery proof XML.")
    parser = etree.XMLParser(resolve_entities=False, load_dtd=False, no_network=True)
    try:
        root = etree.fromstring(raw.encode("utf-8"), parser)
        if root.tag == SOAP + "Envelope":
            body = one(root, SOAP + "Body")
            if len(body) != 1:
                raise ValueError("Expected one delivery notification.")
            root = body[0]
        root_id = root.get("Id", "")
        if (root.tag != MSG + "DeliveryNotification" or not re.fullmatch(r"2\.4\.0(?:-[0-9]{3})?", root.get("Version", ""))
                or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]{0,255}", root_id)
                or len(root.findall(".//" + DS + "Signature")) != 1):
            raise ValueError("Expected a ZUSEMSG 2.4 delivery notification.")
        signature = one(root, DS + "Signature")
        info = one(signature, DS + "SignedInfo")
        refs = [ref.get("URI", "") for ref in info.findall(DS + "Reference")]
        if (len(refs) not in (2, 3) or len(set(refs)) != len(refs) or "#" + root_id not in refs
                or any(not re.fullmatch(r"#[A-Za-z_][A-Za-z0-9_.-]*", uri) for uri in refs)):
            raise ValueError("Expected local references to the whole delivery proof and its signing properties.")
        for reference in info.findall(DS + "Reference"):
            transforms = [t.get("Algorithm") for t in reference.findall(DS + "Transforms/" + DS + "Transform")]
            if reference.get("URI") == "#" + root_id:
                if not transforms or transforms.pop(0) != ENVELOPED:
                    raise ValueError("Expected an enveloped signature over the whole proof.")
            if len(transforms) > 1 or any(algorithm not in C14N for algorithm in transforms):
                raise ValueError("Unsupported signed reference transform.")
        embedded = signature.find(DS + "KeyInfo/" + DS + "X509Data/" + DS + "X509Certificate")
        if (embedded is None or not embedded.text or b64decode("".join(embedded.text.split()), validate=True)
                != cert.public_bytes(serialization.Encoding.DER)):
            raise ValueError("The receipt signer differs from the pinned service certificate.")
        config = XAdESSignatureConfiguration(location="./", expect_references=len(refs),
                                             signature_methods=frozenset({SignatureMethod.RSA_SHA256, SignatureMethod.ECDSA_SHA256}),
                                             digest_algorithms=frozenset({DigestAlgorithm.SHA256}))
        results = XAdESVerifier().verify(root, x509_cert=cert, expect_config=config, id_attribute="Id", parser=parser)
        envelopes = [r.signed_xml for r in results if r.signed_xml is not None and r.signed_xml.tag == MSG + "DeliveryNotification"]
        properties = [r.signed_xml for r in results if r.signed_xml is not None and r.signed_xml.tag == XADES + "SignedProperties"]
        if len(envelopes) != 1 or envelopes[0].get("Id") != root_id or len(properties) != 1:
            raise ValueError("The signature does not cover the delivery notification.")
        signing_time = timestamp(one(properties[0], XADES + "SignedSignatureProperties/" + XADES + "SigningTime").text)
        if not cert.not_valid_before_utc <= signing_time <= cert.not_valid_after_utc:
            raise ValueError("The pinned certificate was outside its validity period at the declared signing time.")
    except (etree.LxmlError, SignXMLException, TypeError, ValueError, OverflowError) as exc:
        raise ValueError("The signed ERV delivery proof could not be verified.") from exc
    return envelopes[0], signing_time


def erv_event(raw, expected, alias, environment, profile):
    try:
        cert = pinned_certificate(profile, "at", environment)
        root, signing_time = verified_receipt(raw, cert)
    except ImportError as exc:
        raise ValueError("Install SignXML to verify an Austrian delivery proof.") from exc
    allowed = {"DeliverySystem", "ZSDeliveryID", "AppDeliveryID", "GZ", "SenderDetails", "ReceiverDetails",
               "Timestamp", "User", "ERVConfirmedDelivery", "AdditionalFormat"}
    allowed_tags = {MSG + name for name in allowed}
    if any(child.tag not in allowed_tags for child in root):
        raise ValueError("Expected an ERV confirmation without competing delivery outcomes.")
    if not one(root, MSG + "DeliverySystem").text or not len(one(root, MSG + "ReceiverDetails")):
        raise ValueError("Expected delivery system and receiver metadata in the signed proof.")
    ident = one(root, MSG + "SenderDetails/" + PERSON + "Identification")
    if one(ident, PERSON + "Type").text != "urn:publicid:gv.at:baseid+XGLN":
        raise ValueError("Expected a GLN sender in the delivery proof.")
    fields = {"sender_gln": one(ident, PERSON + "Value"), "app_delivery_id": one(root, MSG + "AppDeliveryID"),
              "zs_delivery_id": one(root, MSG + "ZSDeliveryID"),
              "erv_code": one(one(root, MSG + "ERVConfirmedDelivery"), MSG + "ERVCode")}
    for field, node in fields.items():
        value = expected.get(field)
        if (not isinstance(value, str) or not value.strip() or not value.isprintable() or alias == value.casefold()
                or len(node) or node.text != value):
            raise ValueError("The proof does not match the sender's original delivery records.")
    when = timestamp(one(root, MSG + "Timestamp").text)
    if when > signing_time:
        raise ValueError("The proof predates the ERV confirmation.")
    stamp = when.isoformat()
    digest = hashlib.sha256(f"{alias}|{LABEL}|{stamp}".encode()).hexdigest()
    return {"id": f"event:{alias}:{digest}", "subject": f"{alias} · {LABEL}", "received_at": stamp}
