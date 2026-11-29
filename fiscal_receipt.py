"""Read a signed Albanian or Montenegrin invoice-registration acknowledgement."""

from base64 import b64decode
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import re
from uuid import UUID


PROFILES = {
    "al": ("https://eFiskalizimi.tatime.gov.al/FiscalizationService/schema", "3"),
    "me": ("https://efi.tax.gov.me/fs/schema", "1"),
}
DS = "{http://www.w3.org/2000/09/xmldsig#}"
SOAP = "{http://schemas.xmlsoap.org/soap/envelope/}"
C14N = "http://www.w3.org/2001/10/xml-exc-c14n#"
ENVELOPED = "http://www.w3.org/2000/09/xmldsig#enveloped-signature"
LABEL = "Invoice registration acknowledged"
DATE_TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:Z|[+-](?:(?:0[0-9]|1[0-3]):[0-5][0-9]|14:00))")


def one(node, path):
    matches = node.findall(path)
    if len(matches) != 1:
        raise ValueError("Expected one receipt element.")
    return matches[0]


def canonical_uuid(value):
    if not isinstance(value, str):
        raise ValueError("Expected a canonical fiscalization identifier.")
    parsed = UUID(value)
    if str(parsed) != value.lower() or parsed.version not in (1, 2, 3, 4, 5):
        raise ValueError("Expected a canonical fiscalization identifier.")
    return value.lower()


def pinned_certificate(profile, country, environment):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes
    from cryptography.x509.oid import NameOID

    if (not isinstance(profile, dict) or profile.get("country") != country
            or profile.get("environment") != environment
            or not re.fullmatch(r"[a-f0-9]{64}", str(profile.get("sha256")))
            or not isinstance(profile.get("certificate"), str)):
        raise ValueError("Select an independently verified signer profile for this country and environment.")
    path = Path(profile["certificate"])
    if not path.is_absolute() or path.as_posix().startswith("//") or any((p / ".git").exists() for p in path.resolve().parents):
        raise ValueError("Configure an external local path to the service signing certificate.")
    with path.open("rb") as source:
        pem = source.read(32769)
    if len(pem) > 32768 or pem.count(b"-----BEGIN CERTIFICATE-----") != 1:
        raise ValueError("Expected one service signing certificate.")
    cert = x509.load_pem_x509_certificate(pem)
    if cert.fingerprint(hashes.SHA256()).hex() != profile["sha256"]:
        raise ValueError("The service certificate differs from its configured fingerprint.")
    if country == "al":
        names = cert.subject.get_attributes_for_oid(NameOID.COMMON_NAME)
        if len(names) != 1 or names[0].value != "GDT eFiskalizimi":
            raise ValueError("Expected the Albanian fiscalization service signer.")
    return cert


def signed_event(raw, expected, alias, country, environment, profile):
    try:
        from cryptography.hazmat.primitives import serialization
        from lxml import etree
        from signxml import DigestAlgorithm, SignatureConfiguration, SignatureMethod, XMLVerifier
        from signxml.exceptions import SignXMLException
    except ImportError as exc:
        raise ValueError("Install the optional SignXML dependency to verify this receipt.") from exc

    request_uuid = canonical_uuid(expected.get("request_uuid"))
    namespace, version = PROFILES[country]
    ns = "{" + namespace + "}"
    if alias in (request_uuid, request_uuid.replace("-", "")):
        raise ValueError("Choose a neutral alias distinct from the original request UUID.")
    if "<!DOCTYPE" in raw or "<!ENTITY" in raw or "\x00" in raw:
        raise ValueError("Unsupported receipt XML.")
    cert = pinned_certificate(profile, country, environment)
    try:
        parser = etree.XMLParser(resolve_entities=False, load_dtd=False, no_network=True)
        root = etree.fromstring(raw.encode("utf-8"), parser)
        if root.tag == SOAP + "Envelope":
            body = one(root, SOAP + "Body")
            if len(body) != 1:
                raise ValueError("Expected one fiscalization SOAP response.")
            root = body[0]
        if root.tag != ns + "RegisterInvoiceResponse" or root.get("Version") != version or root.get("Id") != "Response":
            raise ValueError("Unexpected fiscalization service or version.")
        if {child.tag for child in root} != {ns + "Header", ns + "FIC", DS + "Signature"} or len(root) != 3:
            raise ValueError("Expected one signed registration acknowledgement.")
        signature = one(root, DS + "Signature")
        info = one(signature, DS + "SignedInfo")
        ref = one(info, DS + "Reference")
        transforms = one(ref, DS + "Transforms")
        if (ref.get("URI") != "#Response" or one(info, DS + "CanonicalizationMethod").get("Algorithm") != C14N
                or [t.tag for t in transforms] != [DS + "Transform"] * 2
                or [t.get("Algorithm") for t in transforms] != [ENVELOPED, C14N]):
            raise ValueError("Unexpected XML signature reference or transforms.")
        embedded = one(signature, DS + "KeyInfo/" + DS + "X509Data/" + DS + "X509Certificate")
        if b64decode("".join((embedded.text or "").split()), validate=True) != cert.public_bytes(serialization.Encoding.DER):
            raise ValueError("Receipt signer differs from the configured service certificate.")
        config = SignatureConfiguration(location="./", expect_references=1,
                                       signature_methods=frozenset({SignatureMethod.RSA_SHA256}),
                                       digest_algorithms=frozenset({DigestAlgorithm.SHA256}))
        verified = XMLVerifier().verify(root, x509_cert=cert, expect_config=config, id_attribute="Id").signed_xml
    except (etree.LxmlError, SignXMLException) as exc:
        raise ValueError("Could not verify the fiscalization receipt.") from exc
    if (verified is None or verified.tag != ns + "RegisterInvoiceResponse" or verified.get("Version") != version
            or verified.get("Id") != "Response" or len(verified) != 2
            or {child.tag for child in verified} != {ns + "Header", ns + "FIC"}):
        raise ValueError("The verified element is not the registration response.")
    header = one(verified, ns + "Header")
    fic = one(verified, ns + "FIC")
    if len(fic) or len(header) or canonical_uuid(header.get("RequestUUID")) != request_uuid:
        raise ValueError("The signed response does not match the selected request.")
    for private_id in (canonical_uuid(header.get("UUID")), canonical_uuid(fic.text)):
        if alias == private_id.replace("-", ""):
            raise ValueError("Choose an alias independent of fiscalization identifiers.")
    raw_date = header.get("SendDateTime", "")
    if not DATE_TIME.fullmatch(raw_date):
        raise ValueError("Expected a timestamp with a UTC offset.")
    stamp = datetime.fromisoformat(raw_date).astimezone(timezone.utc)
    if not cert.not_valid_before_utc <= stamp <= cert.not_valid_after_utc:
        raise ValueError("The signer certificate was outside its validity period at the signed response time.")
    normalized = stamp.isoformat()
    digest = hashlib.sha256(f"{alias}|{LABEL}|{normalized}".encode()).hexdigest()
    return {"id": f"event:{alias}:{digest}", "subject": f"{alias} · {LABEL}", "received_at": normalized}
