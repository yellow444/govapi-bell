"""Correlate one saved Panamanian PAC authorization to an operator's fiscal invoice."""

import base64
import re
from xml.etree import ElementTree as ET


def panamanian_receipt(raw, expected, alias, environment):
    if "<!DOCTYPE" in raw or "<!ENTITY" in raw or "\x00" in raw:
        raise ValueError("Unsupported receipt XML.")
    root = ET.fromstring(raw)
    ns = "{http://dgi-fep.mef.gob.pa}" if root.tag.startswith("{") else ""
    if root.tag != ns + "rProtFe":
        raise ValueError("Expected one PAC processing protocol.")

    def one(node, name):
        fields = node.findall(ns + name)
        if len(fields) != 1:
            raise ValueError("Expected a single protocol field.")
        return fields[0]

    cufe = expected.get("cufe")
    if not isinstance(cufe, str) or not re.fullmatch(r"[A-Za-z0-9-]{58,66}", cufe) or cufe.lower() == alias:
        raise ValueError("Configure the invoice CUFE from the operator's record.")
    # The processing protocol and the PAC authorization sent on to DGI have distinct schemas.
    processing, authorization = root.findall(ns + "gInfProt"), root.findall(ns + "gInfFE")
    if len(processing) + len(authorization) != 1:
        raise ValueError("Expected one identifiable PAC protocol.")
    info = (processing or authorization)[0]
    if one(info, "iAmb").text != ("2" if environment == "test" else "1"):
        raise ValueError("The receipt belongs to another environment.")
    number = one(info, "dProtAut").text
    if not isinstance(number, str) or not re.fullmatch(r"[A-Za-z0-9-]{28,40}", number):
        raise ValueError("Missing PAC authorization number.")
    if processing:
        digest = one(info, "dDigVal").text
        if (one(info, "dCUFE").text != cufe or not isinstance(digest, str) or digest != expected.get("invoice_digest")
                or len(digest) != 28 or len(base64.b64decode(digest, validate=True)) != 20):
            raise ValueError("The processing protocol belongs to a different transmitted invoice.")
        result = one(info, "gResProc")
    else:
        if (ns or one(info, "dCufe").text != cufe or not re.fullmatch(r"FE[A-Za-z0-9-]{64}", cufe)
                or len(number) != 40 or number != expected.get("authorization_number")):
            raise ValueError("The PAC authorization does not match the saved reference.")
        result = one(root, "gResProc")
    if one(result, "dCodRes").text != "0260":
        raise ValueError("Expected a PAC authorization for use.")
    return "invoice-use-authorized", "Invoice use authorized"
