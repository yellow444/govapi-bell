"""Read a supplier's saved, correlated FACe consultarFactura staging response."""

from base64 import b64decode
import json
from xml.etree import ElementTree

from invoice_exchange_receipt import unique_fields


ENDPOINT = "https://se-face-webservice.redsara.es/facturasspp2"
SOAP = "{http://schemas.xmlsoap.org/soap/envelope/}"
FACE = "{https://webservice.face.gob.es}"
STATES = {
    "1200": ("invoice-registered", "Invoice registered at FACe"),
    "1300": ("accounting-register", "Invoice entered in the accounting register"),
    "2400": ("obligation-recognized", "Payment obligation recognized"),
    "2500": ("invoice-paid", "Invoice reported paid"),
    "2600": ("invoice-rejected", "Invoice rejected"),
    "3100": ("invoice-cancelled", "Invoice cancelled"),
}


def one(parent, name):
    matches = parent.findall(name)
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous FACe SOAP element.")
    return matches[0]


def leaf(parent, name):
    element = one(parent, name)
    if len(element) or element.text is None:
        raise ValueError("Invalid FACe scalar field.")
    return element.text


def operation(xml, name):
    if not isinstance(xml, str) or any(marker in xml for marker in ("<!DOCTYPE", "<!ENTITY", "\x00")):
        raise ValueError("Expected one SOAP XML document.")
    envelope = ElementTree.fromstring(xml)
    if envelope.tag != SOAP + "Envelope":
        raise ValueError("Expected a SOAP 1.1 envelope.")
    body = one(envelope, SOAP + "Body")
    if len(body) != 1 or body[0].tag != FACE + name:
        raise ValueError("Unexpected FACe SOAP operation.")
    return body[0]


def spanish_receipt(raw, expected, alias, environment):
    register = expected.get("registry_number")
    if (environment != "test" or not isinstance(register, str) or not 1 <= len(register) <= 100
            or not register.isprintable() or not register.strip() or register != register.strip()
            or register.casefold() == alias):
        raise ValueError("Use a neutral alias and the registry number from the original staging receipt.")
    archive = json.loads(raw, object_pairs_hook=unique_fields)
    log = archive.get("log") if isinstance(archive, dict) else None
    entries = log.get("entries") if isinstance(log, dict) else None
    if not isinstance(entries, list) or len(entries) != 1 or not isinstance(entries[0], dict):
        raise ValueError("Provide one original FACe staging query and response.")
    request, response = entries[0].get("request"), entries[0].get("response")
    if (not isinstance(request, dict) or request.get("method") != "POST" or request.get("url") != ENDPOINT
            or not isinstance(response, dict) or response.get("status") != 200):
        raise ValueError("The archive does not contain a successful staging query.")
    post, content = request.get("postData"), response.get("content")
    if not isinstance(post, dict) or not isinstance(content, dict) or not isinstance(content.get("text"), str):
        raise ValueError("The archive needs both original SOAP bodies.")
    if leaf(operation(post.get("text"), "consultarFactura"), "numeroRegistro") != register:
        raise ValueError("The FACe query used a different registry number.")
    text = content["text"]
    if content.get("encoding") == "base64":
        text = b64decode(text, validate=True).decode("utf-8-sig")
    elif content.get("encoding") is not None:
        raise ValueError("Unsupported HAR response encoding.")
    result = one(operation(text, "consultarFacturaResponse"), "return")
    invoice = one(result, "factura")
    if leaf(one(result, "resultado"), "codigo") != "0" or leaf(invoice, "numeroRegistro") != register:
        raise ValueError("FACe did not confirm the original invoice query.")
    state = leaf(one(invoice, "tramitacion"), "codigo")
    if state not in STATES:
        raise ValueError("Unknown FACe invoice processing code.")
    return STATES[state]
