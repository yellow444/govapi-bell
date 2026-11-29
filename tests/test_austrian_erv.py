"""Verify a synthetic ERV confirmation with a freshly generated local signer."""

from datetime import datetime, timedelta, timezone
import hashlib
from pathlib import Path
import tempfile
import unittest
from uuid import uuid4

from austrian_erv_receipt import LABEL, MSG, PERSON, erv_event

try:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID
    from lxml import etree
    from signxml.xades import XAdESSigner
except ImportError:
    XAdESSigner = None


@unittest.skipIf(XAdESSigner is None, "Install signxml>=4.2,<5 to run the signed fixture.")
class AustrianErvTests(unittest.TestCase):
    def test_receipt_and_correlation(self):
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Local fixture only")])
        now = datetime.now(timezone.utc).replace(microsecond=0)
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
                .serial_number(x509.random_serial_number()).not_valid_before(now - timedelta(days=1))
                .not_valid_after(now + timedelta(days=1)).sign(key, hashes.SHA256()))
        record = {"app_delivery_id": uuid4().hex, "zs_delivery_id": str(uuid4()),
                  "erv_code": "Z" + str(1).zfill(6), "sender_gln": str(1).zfill(13)}
        root = etree.Element(MSG + "DeliveryNotification", Version="2.4.0", Id="LocalProof")
        etree.SubElement(root, MSG + "DeliverySystem").text = "https://delivery.example.invalid/"
        etree.SubElement(root, MSG + "ZSDeliveryID").text = record["zs_delivery_id"]
        etree.SubElement(root, MSG + "AppDeliveryID").text = record["app_delivery_id"]
        etree.SubElement(root, MSG + "GZ").text = "fixture"
        sender = etree.SubElement(root, MSG + "SenderDetails")
        identifier = etree.SubElement(sender, PERSON + "Identification")
        etree.SubElement(identifier, PERSON + "Value").text = record["sender_gln"]
        etree.SubElement(identifier, PERSON + "Type").text = "urn:publicid:gv.at:baseid+XGLN"
        etree.SubElement(etree.SubElement(sender, PERSON + "CorporateBody"), PERSON + "FullName").text = "Fixture sender"
        receiver = etree.SubElement(root, MSG + "ReceiverDetails")
        receiver_id = etree.SubElement(receiver, PERSON + "Identification")
        etree.SubElement(receiver_id, PERSON + "Value").text = str(2).zfill(13)
        etree.SubElement(receiver_id, PERSON + "Type").text = "urn:publicid:gv.at:baseid+XGLN"
        etree.SubElement(etree.SubElement(receiver, PERSON + "CorporateBody"), PERSON + "FullName").text = "Fixture receiver"
        etree.SubElement(root, MSG + "Timestamp").text = now.isoformat()
        etree.SubElement(etree.SubElement(root, MSG + "ERVConfirmedDelivery"), MSG + "ERVCode").text = record["erv_code"]
        signed = XAdESSigner().sign(root, key=key, cert=[cert], reference_uri="#LocalProof", id_attribute="Id")
        xml = etree.tostring(signed, encoding="unicode")
        with tempfile.TemporaryDirectory() as folder:
            pem = Path(folder, "signer.pem")
            pem.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
            profile = {"country": "at", "environment": "test", "certificate": str(pem),
                       "sha256": hashlib.sha256(cert.public_bytes(serialization.Encoding.DER)).hexdigest()}
            def read(raw=xml, expected=record, selected="test"):
                return erv_event(raw, expected, "my-letter", selected, profile)
            event = read()
            self.assertEqual(event["subject"], "my-letter · " + LABEL)
            self.assertEqual(event["received_at"], now.isoformat())
            for field, private in record.items():
                self.assertNotIn(private, str(event))
                with self.subTest(field=field), self.assertRaises(ValueError):
                    read(expected={**record, field: "wrong"})
            for doc in (xml.replace(record["erv_code"], "altered"), etree.tostring(root, encoding="unicode")):
                with self.assertRaises(ValueError):
                    read(raw=doc)
            with self.assertRaises(ValueError):
                read(selected="prod")
