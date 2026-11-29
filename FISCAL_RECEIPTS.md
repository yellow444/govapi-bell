# Import a signed invoice registration receipt

Albania and Montenegro return a signed acknowledgement to the system that registered the invoice. Importing the original XML records one event, **Invoice registration acknowledged**, at the service's signed response time. An operator needs read access to the issuing organization's receipt and request log. Bell can run offline after installation.

1. Install the XML signature verifier in the Python environment used to run Bell.

   ```shell
   python -m pip install "signxml>=4.2,<5"
   ```

2. Obtain the service's **message-signing leaf certificate** for the relevant country, environment and period through a trusted independent channel. Confirm its chain and revocation status with the fiscal authority or your integration administrator. Check that they can identify that particular signer as belonging to the claimed environment. If the same key is shared or the environment cannot be established independently, leave the record unimported. Bell checks a pinned leaf certificate locally. Chain, revocation and environment attribution depend on this separate provisioning step. The registration response's embedded certificate alone cannot establish trust.

3. Store the verified PEM and a separate, access-controlled trust profile outside your repositories. Obtain the SHA-256 fingerprint of the **DER-encoded** certificate independently and enter it as 64 lowercase hex digits without separators. Keep a profile for each country, environment and certificate rotation. Use `al` or `me` and `test` or `prod`.

   ```json
   {
     "country": "al",
     "environment": "test",
     "certificate": "/absolute/local/path/to/service-signer.pem",
     "sha256": "<independently-verified-lowercase-sha256>"
   }
   ```

4. From the original outgoing request log, map its header UUID to a neutral local alias. Keep this mapping, the original response XML, and all output files outside the repositories. The response may be the original SOAP 1.1 envelope or its unmodified signed application element.

   ```json
   {
     "country": "al",
     "organization": "sample-office",
     "environment": "test",
     "references": {"sample-invoice": {"request_uuid": "<original-registration-request-uuid>"}}
   }
   ```

5. Run the importer from Bell. Supply the corresponding country and environment in both files. Pipe the verified event to the archiver.

   ```shell
   python receipt_snapshot.py --config "<external-mapping.json>" --trust-profile "<external-trust-profile.json>" --reference sample-invoice --input "<original-response.xml>" | python bell.py --input - --db "<external-bell.db>" --output "<external-feed.json>"
   ```

6. From Core, load `python serve.py --plugin plugins/al.json --bell-feed "<external-feed.json>"` (use `plugins/me.json` for Montenegro). Select the country or call `list_notifications(country="al", reference="sample-invoice")` through the read-only MCP. The archive carries the alias, label and normalized UTC `timestamp`. Re-importing the same acknowledgement into the same archive produces one event.

Bell verifies an enveloped RSA-SHA256 signature over the entire versioned registration response, compares its signer to the pinned certificate, checks the certificate validity interval at the signed time, and matches the signed request UUID to the local mapping. The authority's fiscal code and the response UUID stay local. The signed time is the authority's claimed response time. This import does not contact a timestamping service or determine whether an invoice was subsequently paid, corrected or cancelled.
