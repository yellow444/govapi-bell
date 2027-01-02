"""Archive authorized notification snapshots or Notify delivery observations."""
import argparse
from contextlib import closing
from datetime import date, datetime, timezone
import hashlib
from http.client import HTTPConnection, HTTPException
import json
from pathlib import Path
import re
import sqlite3
import sys
from tempfile import NamedTemporaryFile
from urllib.parse import urlencode

import madrid_observations as madrid
import mdex_receipts as mdex
import vies_observations as vies

from public_case_watch import AZ_STATES, az_observation, sc_observation
from public_case_watch import mh_report_key, MH_ACTIVE, BY_SPT_ACK, BY_SPT_ENVIRONMENTS, by_receipt_time, by_registration, bf_observation, GD_STATES, gd_observation, sn_observation, sz_publication, tl_publication, UZ_REISSUE, uz_observation
from public_case_watch import SEQUENCED_SOURCES, SL_SIGNED, sl_signed_on, lc_observation, WIPO_CASES, wipo_observation
from public_case_watch import LIBERIA_AWARD, liberia_observation_key
from public_case_watch import LI_TRUST, li_trust_observation, KG_AWARD, kg_award_dates, BS_STATES, bs_observation, VC_INSURANCE, vc_period, KOSOVO_AWARD, LAOREG_LISTED, laoreg_dates, BANGLADESH_AWARD, bppa_dates, public_attribution
from korean_document_events import document_snapshot
from serbian_invoice_changes import invoice_snapshot
from south_african_procurement_award import CODE as ZA_CODE, LABEL as ZA_LABEL
import south_african_procurement_award as etenders


ORGANIZATION = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
MY_PILOT_ALIAS = "my-pilot-invoice"
BJ_CONFIRMED = "DGI confirmation security elements received"
CY_ACCEPTED = "Email request accepted by CY Notify TEST"
PILOT_ALIASES = {"cd": "my-edef-test", "bj": "my-emecef-test", "cy": "my-cy-test-email", "cg": "my-sfec-test", "no": "my-tt02-message", "it": "my-io-test", "my": MY_PILOT_ALIAS}
POST_RECEIPT_ENVIRONMENTS = {"ci": "test", "do": "prod", "es": "test", "jo": "prod", "md": "test", "pk": "test", "se": "test", "ua": "prod", "uy": "prod", "za": "prod", "zm": "prod"}
CBMS_BILL_OUTCOMES = {
    "bill-report-succeeded": "Bill reporting succeeded",
    "bill-number-already-exists": "Bill number already exists",
}
PUBLIC_COUNTRIES = ("sl", *WIPO_CASES, "sg", "dj", "ba", *SEQUENCED_SOURCES, "be", "mz", "cm", "ss", "gw", "ni", "lb", "ad", "et", "us", "by", "bf", "gd", "sn", "gm", "kh", "tl", "sc", "mh", "sz", "az", "lc", "kw", "uz", "li", "lr", "kg", "bs", "vc", "xk", "to", "pg", "sb", "la", "ae", "au", "bb", "bd", "bh", "bt", "ki", "bw", "ch", "cn", "dk", "ee", "fi", "gh", "gy", "hn", "hr", "id", "il", "in", "ke", "lk", "lv", "ma", "mk", "mn", "mo", "mv", "na", "ng", "nz", "ph", "tr", "tt", "tw", "tz", "ug", "vn")
PL_BUYER_STATE = "Invoice XML retrieved as buyer in KSeF TEST"
PL_BUYER_SOURCE = "Ministry of Finance · KSeF TEST buyer access"
TN_STATE = "Matched invoice and TTN reference in retained SFTP response"
TN_SOURCE = "TTN El Fatoora · operator-retained SFTP in/out files"
RW_RECEIPT = "Normal-sale receipt issued by the VSDC"
NE_RECEIPT = "Sale closed by the local MCF"
TEST_MILESTONES = {"cg": ("SFEC sandbox sales invoice", "Invoice fiscally certified"),
                   "no": ("Altinn TT02 correspondence", "Correspondence published"),
                   "it": ("App IO sandbox message", "Sandbox message created"),
                   "my": ("MyInvois sandbox pilot invoice", "Invoice validated"),
                   "sk": ("eDesk delivery notice", "Delivery notice received"),
                   "si": ("incoming tax authority reply", "Reply deposited")}


def provider_snapshot(country, reference, organization, environment, port, *, vat_receipt=False, ksef_buyer=False, by_import=False, mdex_receipt=False):
    params = {"country": country, "reference": reference}
    eis_read = country == "ph" and environment == "test"
    if mdex_receipt:
        mdex.check_scope(country, reference, environment)
        params["watch"] = "1"
    public_read = not (by_import or mdex_receipt) and country in PUBLIC_COUNTRIES and (country not in ("fi", "ph") or environment == "prod")
    if country in ("ir", "ls"):
        from public_case_watch import fixed_alias

        if environment not in ("specimen", "test", "prod") or not fixed_alias(reference):
            raise ValueError("Select the declared invoice environment and a fixed alias.")
        params["watch"] = "1"
    if public_read or country in ("ua", "za"):
        from public_case_watch import PUBLIC_STATES, fixed_alias

        if environment != "prod" or not fixed_alias(reference):
            raise ValueError("Public register observations require prod and a fixed local alias.")
        params["watch"] = "1"
    if country in PILOT_ALIASES and (environment != "test" or reference != PILOT_ALIASES[country]):
        raise ValueError("Use the fixed alias of the configured sandbox pilot.")
    if eis_read or country in PILOT_ALIASES or country in ("ws", "vu", "bg", "bo", "gr", "hu", "jp", "pe", "pt", "ro", "rs", "rw", "tn", "ne", "kr"):
        params["watch"] = "1"
    if by_import:
        from public_case_watch import fixed_alias
        if country != "by" or environment not in BY_SPT_ENVIRONMENTS or not fixed_alias(reference):
            raise ValueError("Choose a local SPT import receipt and its declared environment.")
        params["watch"] = "1"
    if ksef_buyer:
        from public_case_watch import fixed_alias

        if country != "pl" or environment != "test" or not fixed_alias(reference):
            raise ValueError("Use a fixed buyer alias for the Polish KSeF TEST service.")
        params["watch"] = "1"
    path = "/api/provider-status?" + urlencode(params)
    if country == "pl" and not ksef_buyer:
        path = "/api/ksef-test/applications/" + reference
    if vat_receipt:
        if country != "gb" or environment != "test" or not re.fullmatch(r"vat-[0-9a-f]{20}", reference):
            raise ValueError("Select the UK sandbox VAT operation alias from Core.")
        path = "/api/hmrc-vat-test/return/" + reference
    connection = HTTPConnection("127.0.0.1", port, timeout={"hk": 40, "lr": 60, "cm": 150, "ss": 75, "dj": 65, "bn": 65, "sm": 40, "jm": 80, "mz": 45, "gw": 90, "ni": 190, "gm": 45, "sc": 45, "hn": 150, "ae": 60, "kw": 45, "lc": 60, "ph": 35, "pg": 150, "to": 90}.get(country, 20))
    try:
        connection.request("GET", path, headers={"Accept": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError(f"Core returned HTTP {response.status}. Check the local alias and provider access.")
        limit = (512 if country == "sg" else 256) * 1024
        body = response.read(limit + 1)
        if len(body) > limit:
            raise ValueError("The Core response exceeded the size limit.")
        status = json.loads(body)
    except (OSError, HTTPException, UnicodeError, json.JSONDecodeError):
        raise ValueError("Could not read delivery status from local Core.") from None
    finally:
        connection.close()
    if not isinstance(status, dict):
        raise ValueError("Expected a provider status from Core.")
    if country == "za":
        return etenders.live_snapshot(status, reference, organization)
    if mdex_receipt:
        return mdex.observation(status, country, organization)
    if by_import:
        stamp, binding = status.get("receipt_time_local"), status.get("binding")
        if (status.get("country") != "by" or status.get("environment") != environment
                or status.get("environment_source") != "operator-declared" or status.get("state") != BY_SPT_ACK
                or not isinstance(binding, str) or not re.fullmatch(r"[a-f0-9]{64}", binding)
                or not isinstance(stamp, str)):
            raise ValueError("Core did not confirm the selected SPT import receipt.")
        compact = stamp.translate(str.maketrans("", "", "-: "))
        if by_receipt_time(compact)["receipt_time_local"] != stamp:
            raise ValueError("Core returned an invalid SPT receipt time.")
        item = {"id": f"spt-import:{reference}:{compact}", "subject": f"{reference} · {BY_SPT_ACK}",
                "received_at": datetime.now(timezone.utc).isoformat()}
        return {"schema": 1, "country": country, "organization": organization, "environment": environment,
                "environment_source": "operator-declared", "case_binding": (reference, binding), "items": [item]}
    if vat_receipt:
        events = status.get("events")
        if (status.get("environment") != "test" or status.get("operation") != reference
                or status.get("state") != "Filed return matched" or not isinstance(events, list) or len(events) != 1
                or not isinstance(events[0], dict) or events[0].get("type") != "VAT return processed"
                or not isinstance(events[0].get("timestamp"), str)):
            raise ValueError("Core has no matched processing receipt for this return.")
        stamp = datetime.fromisoformat(events[0]["timestamp"])
        if stamp.utcoffset() is None:
            raise ValueError("The HMRC receipt needs a provider timestamp with a timezone.")
        return {"schema": 1, "country": country, "organization": organization, "environment": environment,
                "items": [{"id": f"vat:{reference}:processed", "subject": reference + " · VAT return processed",
                           "received_at": stamp.astimezone(timezone.utc).isoformat()}]}
    if eis_read:
        from public_case_watch import fixed_alias

        labels = {"verified": "Invoice passed EIS TEST verification", "failed": "Invoice failed EIS TEST verification",
                  "processing": "EIS submission processing", "unavailable": "EIS submission could not be processed"}
        stage, binding = status.get("result_stage"), status.get("binding")
        if (status.get("country") != "ph" or status.get("environment") != "test" or not fixed_alias(reference)
                or status.get("kind") != "BIR EIS TEST invoice inquiry" or not isinstance(stage, str)
                or stage not in labels or status.get("state") != labels[stage]
                or not isinstance(binding, str) or not re.fullmatch("[a-f0-9]{64}", binding)):
            raise ValueError("Expected a matched BIR EIS certification result.")
        items = []
        if stage in ("verified", "failed"):
            items.append({"id": f"eis:{reference}:{stage}", "subject": f"{reference} · {labels[stage]}",
                          "received_at": datetime.now(timezone.utc).isoformat()})
        return {"schema": 1, "country": country, "organization": organization, "environment": environment,
                "case_binding": [reference, binding], "items": items}
    if country == "pe":
        from public_case_watch import fixed_alias

        binding, state = status.get("binding"), status.get("cdr_state")
        if (environment != "test" or status.get("country") != country or status.get("environment") != environment
                or status.get("kind") != "fiscal batch processing" or not fixed_alias(reference)
                or not isinstance(binding, str) or not re.fullmatch("[a-f0-9]{64}", binding)):
            raise ValueError("Choose the original SUNAT BETA summary and processing ticket.")
        items = []
        if state == "Pending" and status.get("state") == "Processing":
            pass
        elif state in ("Accepted", "Rejected") and status.get("state") in ("Processed successfully", "Processed with errors"):
            day = status.get("cdr_date")
            if not isinstance(day, str) or date.fromisoformat(day).isoformat() != day:
                raise ValueError("Expected the receipt generation date.")
            items.append({"id": f"sunat:{reference}:{state.lower()}-{day}",
                          "subject": f"{reference} · Daily summary {state.lower()} · {day}",
                          "received_at": datetime.now(timezone.utc).isoformat()})
        else:
            raise ValueError("SUNAT has not returned a matched daily summary receipt.")
        return {"schema": 1, "country": country, "organization": organization, "environment": environment,
                "case_binding": (reference, binding), "items": items}
    if country == "bg":
        stamp = status.get("opened_at")
        binding = status.get("binding")
        state = status.get("state")
        if (reference != "my-ssev-test" or country != status.get("country") or environment != "test"
                or status.get("environment") != environment or status.get("kind") != "SSeV TEST institutional message"
                or not isinstance(binding, str) or not re.fullmatch(r"[0-9a-f]{64}", binding)
                or state not in ("Sent", "Opened by recipient") or (state == "Sent") != (stamp is None)):
            raise ValueError("Choose the confirmed institutional SSeV TEST message.")
        items = []
        if stamp is not None:
            if not isinstance(stamp, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,7})?Z?", stamp):
                raise ValueError("Invalid SSeV opening time.")
            datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            items.append({"id": f"ssev:{reference}:opened", "subject": f"{reference} · Opened by recipient · {stamp}",
                          "received_at": datetime.now(timezone.utc).isoformat()})
        return {"schema": 1, "country": country, "organization": organization, "environment": environment,
                "case_binding": (reference, binding), "items": items}
    if country in ("ws", "vu"):
        from public_case_watch import fixed_alias

        stamp, binding = status.get("sdc_time"), status.get("binding")
        if (environment != "test" or status.get("environment") != environment or status.get("country") != country
                or status.get("state") != "Signed invoice returned" or status.get("source") != "TaxCore shared vendor sandbox"
                or status.get("kind") != "signed fiscal invoice" or not fixed_alias(reference) or not isinstance(binding, str)
                or not re.fullmatch("[0-9a-f]{64}", binding) or not isinstance(stamp, str)
                or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,7})?(?:Z|[+-][0-9]{2}:[0-9]{2})?", stamp)):
            raise ValueError("Expected the selected issuer's retained sandbox invoice.")
        datetime.fromisoformat(stamp)
        item = {"id": f"taxcore:{reference}:signed", "subject": f"{reference} · Signed invoice returned · {stamp}",
                "received_at": datetime.now(timezone.utc).isoformat()}
        return {"schema": 1, "country": country, "organization": organization, "environment": environment,
                "case_binding": [reference, binding], "items": [item]}
    if country == "pt":
        binding = status.get("binding")
        if (environment != "test" or status.get("environment") != environment or reference != "my-feap-test"
                or status.get("country") != country or status.get("kind") != "FE-AP preproduction invoice upload"
                or not isinstance(binding, str) or not re.fullmatch(r"[a-f0-9]{64}", binding)):
            raise ValueError("Choose the original Portuguese preproduction upload.")
        outcomes = {"FE-AP processing finished": "finished", "FE-AP processing error": "error"}
        state = status.get("state")
        if state not in outcomes:
            raise ValueError("The processing monitor has not confirmed this request.")
        observed = datetime.now(timezone.utc).isoformat()
        items = [{"id": f"feap:{reference}:{outcomes[state]}", "subject": f"{reference} · {state}", "received_at": observed}]
        message = status.get("message_status")
        if message and message != "Queue message unconfirmed":
            codes = {"Accepted by technical validation": "ACCEPTED", "Technical validation failed": "ERROR",
                     "Received by the buyer's FE-AP portal": "1", "Adjustment requested": "14",
                     "Returned by buyer": "22", "Processed by buyer": "11", "Submitted for payment": "33"}
            day = status.get("message_date")
            if (state != "FE-AP processing finished" or message not in codes or not isinstance(day, str)
                    or date.fromisoformat(day).isoformat() != day or status.get("message_source") != "Operator-saved FE-AP status message"):
                raise ValueError("Expected a dated FE-AP status message for the uploaded invoice.")
            items.append({"id": f"feap:{reference}:{codes[message]}-{day}", "subject": f"{reference} · {message} · {day}",
                          "received_at": observed})
        return {"schema": 1, "country": country, "organization": organization, "environment": environment,
                "case_binding": (reference, binding), "items": items}
    if country == "gr":
        binding = status.get("binding")
        state = status.get("state")
        matched = "Transmitted invoice matched in myDATA"
        if (reference != "my-mydata-test" or country != status.get("country") or environment != "test"
                or status.get("environment") != environment or status.get("kind") != "AADE development ERP invoice"
                or state not in ("MARK assigned; invoice read-back pending", matched)
                or not isinstance(binding, str) or not re.fullmatch(r"[0-9a-f]{64}", binding)):
            raise ValueError("Select the controlled development invoice with its own myDATA MARK.")
        items = []
        if state == matched:
            items.append({"id": f"receipt:{reference}:invoice-matched", "subject": f"{reference} · {matched}",
                          "received_at": datetime.now(timezone.utc).isoformat()})
        return {"schema": 1, "country": country, "organization": organization, "environment": environment,
                "case_binding": (reference, binding), "items": items}
    if country == "ro":
        matched = status.get("receipt_matched")
        binding = status.get("binding")
        if (reference != "my-anaf-test" or country != status.get("country") or environment != "test"
                or status.get("environment") != "test" or status.get("kind") != "ANAF TEST sales invoice"
                or not isinstance(binding, str) or not re.fullmatch(r"[a-f0-9]{64}", binding)
                or type(matched) is not bool or matched != (status.get("state") == "Invoice validated and processed")):
            raise ValueError("Choose the ANAF TEST pilot and its matched processing response.")
        items = []
        if matched:
            items.append({"id": f"receipt:{reference}:original-matched",
                          "subject": f"{reference} · ANAF returned the original uploaded invoice",
                          "received_at": datetime.now(timezone.utc).isoformat()})
        return {"schema": 1, "country": country, "organization": organization, "environment": environment,
                "case_binding": (reference, binding), "items": items}
    if country == "tn":
        from public_case_watch import fixed_alias

        stamp, binding = status.get("reference_date_printed"), status.get("binding")
        if (environment != "test" or status.get("country") != "tn" or status.get("environment") != "test"
                or status.get("environment_source") != "operator-declared" or not fixed_alias(reference)
                or status.get("kind") != "El Fatoora retained SFTP response" or status.get("source") != TN_SOURCE
                or status.get("state") != TN_STATE or not isinstance(stamp, str) or not re.fullmatch(r"[0-9]{6}", stamp)
                or not isinstance(binding, str) or not re.fullmatch(r"[0-9a-f]{64}", binding)):
            raise ValueError("Select one matching operator-retained TTN TEST invoice response.")
        datetime.strptime(stamp, "%d%m%y")
        item = {"id": f"teif:{reference}:{stamp}", "subject": f"{reference} · {TN_STATE} · {stamp}",
                "received_at": datetime.now(timezone.utc).isoformat()}
        return {"schema": 1, "country": country, "organization": organization, "environment": environment,
                "environment_source": "operator-declared", "case_binding": (reference, binding), "items": [item]}
    if country in ("rw", "ne"):
        from public_case_watch import fixed_alias

        if country == "ne":
            prefix, kind, state = "secef", "Niger SECeF local MCF receipt", NE_RECEIPT
            if environment not in ("demo", "test", "prod") or status.get("source") != "Niger SECeF · retained MCF close exchange and receipt":
                raise ValueError("Select the declared environment of a retained Niger MCF receipt.")
        else:
            prefix, kind, state = "vsdc", "Rwanda VSDC normal-sale receipt", RW_RECEIPT
            if environment != "test":
                raise ValueError("Select the operator-declared Rwanda VSDC test environment.")

        value = status.get("receipt_issued_local")
        binding = status.get("binding")
        if (country != status.get("country") or status.get("environment") != environment
                or status.get("environment_source") != "operator-declared" or not fixed_alias(reference)
                or status.get("kind") != kind or status.get("state") != state or not isinstance(binding, str)
                or not re.fullmatch("[a-f0-9]{64}", binding) or not isinstance(value, str)
                or not re.fullmatch("[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}", value)):
            raise ValueError("Select a matched normal-sale receipt from the operator-declared Test VSDC.")
        issued = datetime.fromisoformat(value)
        item = {"id": f"{prefix}:{reference}:{issued:%Y%m%d%H%M%S}", "subject": f"{reference} · {state} · {value}",
                "received_at": datetime.now(timezone.utc).isoformat()}
        return {"schema": 1, "country": country, "organization": organization, "environment": environment,
                "environment_source": "operator-declared", "case_binding": (reference, binding), "items": [item]}
    if country == "bo":
        from public_case_watch import fixed_alias

        labels = {"pending": "Batch validation pending", "observations": "Batch validation has observations", "validated": "Batch validated"}
        codes = {label: code for code, label in labels.items()}
        state, binding = status.get("state"), status.get("binding")
        if (environment != "test" or status.get("environment") != "test" or status.get("country") != country
                or status.get("kind") != "SIAT PILOTO mass invoice batch" or not fixed_alias(reference)
                or not isinstance(binding, str) or not re.fullmatch(r"[0-9a-f]{64}", binding)
                or not isinstance(state, str) or state not in codes):
            raise ValueError("Choose an authorized PILOTO batch with a matched SIAT receipt.")
        return {"schema": 1, "country": country, "organization": organization, "environment": environment,
                "case_binding": (reference, binding),
                "items": [{"id": f"receipt:{reference}:{codes[state]}", "subject": f"{reference} · {state}",
                           "received_at": datetime.now(timezone.utc).isoformat()}]}
    if country in ("bj", "cd"):
        prefix, kind, source = (
            ("emecef", "e-MECeF TEST sale", "DGI e-MECeF TEST · local invoice journal") if country == "bj" else
            ("edef", "DGI RDC e-DEF TEST sale", "DGI RDC e-DEF TEST · local sale journal")
        )
        binding = status.get("binding")
        if (status.get("country") != country or status.get("environment") != "test" or status.get("kind") != kind
                or status.get("source") != source or status.get("state") != BJ_CONFIRMED
                or not isinstance(binding, str) or not re.fullmatch(r"[0-9a-f]{64}", binding)):
            raise ValueError("Expected the matching DGI TEST fiscal confirmation receipt.")
        item = {"id": f"{prefix}:{reference}:confirmed", "subject": f"{reference} · {BJ_CONFIRMED}",
                "received_at": datetime.now(timezone.utc).isoformat()}
        return {"schema": 1, "country": country, "organization": organization, "environment": environment,
                "case_binding": (reference, binding), "items": [item]}
    if country == "cy":
        binding = status.get("binding")
        if (status.get("country") != country or status.get("environment") != "test"
                or status.get("source") != "CY Notify TEST · local submission journal"
                or status.get("kind") != "CY Notify TEST email request" or status.get("state") != CY_ACCEPTED
                or not isinstance(binding, str) or not re.fullmatch(r"[0-9a-f]{64}", binding)):
            raise ValueError("Expected a matched CY Notify TEST gateway receipt.")
        item = {"id": f"cy-notify:{reference}:accepted", "subject": f"{reference} · {CY_ACCEPTED}",
                "received_at": datetime.now(timezone.utc).isoformat()}
        return {"schema": 1, "country": country, "organization": organization, "environment": environment,
                "case_binding": (reference, binding), "items": [item]}
    if country == "hu":
        from public_case_watch import fixed_alias

        state = status.get("state")
        if (status.get("country") != "hu" or status.get("kind") != "invoice report processing"
                or environment != "test" or status.get("environment") != environment
                or status.get("source") != "NAV Online Invoice TEST · selected invoice report"
                or state not in ("RECEIVED", "PROCESSING", "SAVED", "DONE", "ABORTED") or not fixed_alias(reference)
                or not re.fullmatch(r"[0-9a-f]{64}", str(status.get("binding", "")))):
            raise ValueError("Select one matched NAV TEST reporting item.")
        item = {"id": f"receipt:{reference}:{state}", "subject": f"{reference} · {state}",
                "received_at": datetime.now(timezone.utc).isoformat()}
        return {"schema": 1, "country": country, "organization": organization, "environment": environment,
                "case_binding": (reference, status["binding"]), "items": [item]}
    if country == "kr":
        return document_snapshot(status, reference, organization, environment)
    if country == "rs":
        return invoice_snapshot(status, reference, organization, environment)
    if country == "jp":
        from public_case_watch import fixed_alias

        binding = status.get("binding")
        listed = status.get("selected_notice_listed")
        if (environment != "test" or status.get("environment") != "test" or status.get("country") != "jp"
                or status.get("kind") != "e-Gov verification application" or not fixed_alias(reference)
                or type(listed) is not bool or not isinstance(binding, str) or not re.fullmatch(r"[0-9a-f]{64}", binding)):
            raise ValueError("Expected a matched e-Gov verification application and notice.")
        items = []
        if listed:
            items.append({"id": f"receipt:{reference}:notice-listed", "subject": f"{reference} · Selected application notice listed",
                          "received_at": datetime.now(timezone.utc).isoformat()})
        return {"schema": 1, "country": country, "organization": organization, "environment": environment,
                "case_binding": (reference, binding), "items": items}
    if country == "se":
        from swedish_mail_observation import distribution_observation

        return distribution_observation(status, reference, organization, environment)
    if country == "ua" and (status.get("environment") != "prod" or status.get("country") != "ua"
                            or status.get("kind") != "Prozorro procurement complaint"
                            or not isinstance(status.get("binding"), str)
                            or not re.fullmatch(r"[0-9a-f]{64}", status["binding"])):
        raise ValueError("Expected a published Prozorro complaint.")
    if country == "fi" and not public_read and status.get("kind") != "outbound message event":
        raise ValueError("Select a Suomi.fi QA outbound message for provider events.")
    if country == "ls":
        from public_case_watch import LS_ACK, LS_SPECIMEN, status_code

        expected = LS_SPECIMEN if environment == "specimen" else LS_ACK
        binding = status.get("binding")
        if (status.get("country") != "ls" or status.get("environment") != environment
                or status.get("environment_source") != "operator-declared" or status.get("code") != status_code(expected)
                or not isinstance(binding, str) or not re.fullmatch(r"[a-f0-9]{64}", binding)):
            raise ValueError("The signed Lekuka receipt does not match the selected environment.")
        return {"schema": 1, "country": country, "organization": organization, "environment": environment,
                "environment_source": "operator-declared", "case_binding": (reference, binding),
                "items": [{"id": f"watch:{reference}:{status_code(expected)}", "subject": f"{reference} · {expected}",
                           "received_at": datetime.now(timezone.utc).isoformat()}]}
    if country == "ir":
        from public_case_watch import PUBLIC_STATES

        source = iran_environment_source(environment, status.get("environment_source"))
        code, binding = status.get("code"), status.get("binding")
        if (status.get("country") != "ir" or status.get("environment") != environment
                or not isinstance(code, str)
                or code not in PUBLIC_STATES["ir"] or not isinstance(binding, str)
                or not re.fullmatch(r"[a-f0-9]{64}", binding)):
            raise ValueError("The Iranian invoice response does not match the declared environment and record.")
        return {"schema": 1, "country": country, "organization": organization, "environment": environment,
                "environment_source": source, "case_binding": (reference, binding),
                "items": [{"id": f"watch:{reference}:{code}", "subject": f"{reference} · {PUBLIC_STATES['ir'][code]}",
                           "received_at": datetime.now(timezone.utc).isoformat()}]}
    if country in WIPO_CASES:
        code, binding = status.get("code"), status.get("binding")
        if (status.get("country") != country or status.get("environment") != "prod"
                or code not in WIPO_CASES[country][1] or not isinstance(binding, str)
                or not re.fullmatch(r"[a-f0-9]{64}", binding)):
            raise ValueError("Core did not confirm the selected WIPO case outcome.")
        if code == "terminated" and "decision_date" in status:
            raise ValueError("The terminated WIPO row does not establish a decision date.")
        value = f"{code}.{status.get('decision_date')}" if code != "terminated" else code
        observation = wipo_observation(country, value)
        return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                "case_binding": (reference, binding),
                "items": [{"id": f"wipo-{country}:{reference}:{value}", "subject": f"{reference} · {observation['status']}",
                           "received_at": datetime.now(timezone.utc).isoformat()}]}
    if public_read:
        code, binding = status.get("code"), status.get("binding")
        if (status.get("environment") != "prod" or status.get("country") != country
                or not isinstance(code, str) or (country != "ss" and code not in PUBLIC_STATES[country])
                or not isinstance(binding, str) or not re.fullmatch(r"[0-9a-f]{64}", binding)):
            raise ValueError("Core returned an unrecognized public observation.")
        if country in ("ss", "cm") or country == "lr" and "observation" in status:
            from public_case_watch import cm_observation, ss_observation, liberia_tender_observation, status_code
            from public_case_watch import LIBERIA_BUYER, liberia_buyer_observation
            from public_case_watch import LIBERIA_DECISION, liberia_decision_observation
            from public_case_watch import LIBERIA_SUPPLIER, liberia_supplier_observation
            from public_case_watch import LIBERIA_BUYER_AWARDS, liberia_buyer_awards_observation

            value = status.get("observation")
            source, parse = {"ss": ("ppdaa", ss_observation), "cm": ("armp", cm_observation),
                             "lr": ("ppcc-tender", liberia_tender_observation)}[country]
            if country == "lr" and code == status_code(LIBERIA_BUYER):
                source, parse = "ppcc-buyer", liberia_buyer_observation
            if country == "lr" and code == status_code(LIBERIA_DECISION):
                source, parse = "ppcc-decision", liberia_decision_observation
            if country == "lr" and code == status_code(LIBERIA_SUPPLIER):
                source, parse = "ppcc-supplier", liberia_supplier_observation
            if country == "lr" and code == status_code(LIBERIA_BUYER_AWARDS):
                source, parse = "ppcc-buyer-awards", liberia_buyer_awards_observation
            observation = parse(value)
            if source == "ppcc-decision" and binding != hashlib.sha256(f"lr|award:{observation['award_id']}".encode()).hexdigest():
                raise ValueError("The PPCC decision does not match the binding.")
            label = LIBERIA_DECISION if source == "ppcc-decision" else observation["status"]
            if status_code(label) != code:
                raise ValueError("The status differs from the procurement details.")
            return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                    "case_binding": (reference, binding),
                    "items": [{"id": f"{source}:{reference}:1.{value}",
                               "subject": f"{reference} · {label}",
                               "received_at": datetime.now(timezone.utc).isoformat()}]}
        if country == "sg":
            from public_case_watch import gebiz_event

            value = status.get("gebiz")
            observation = gebiz_event(f"1.{value}")
            return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                    "case_binding": (reference, binding),
                    "items": [{"id": f"gebiz:{reference}:1.{value}",
                               "subject": f"{reference} · {observation['status']}",
                               "received_at": datetime.now(timezone.utc).isoformat()}]}
        if country == "dj":
            from public_case_watch import CNMP_STATE, cnmp_event

            value = status.get("cnmp")
            observation = cnmp_event(f"1.{value}")
            if PUBLIC_STATES[country][code] != CNMP_STATE:
                raise ValueError("Invalid CNMP status code.")
            return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                    "case_binding": (reference, binding),
                    "items": [{"id": f"cnmp:{reference}:1.{value}",
                               "subject": f"{reference} · {observation['status']}",
                               "received_at": datetime.now(timezone.utc).isoformat()}]}
        if country == "ba":
            from public_case_watch import ba_observation

            value = status.get("procurement")
            observation = ba_observation(value)
            if observation["status"] != PUBLIC_STATES[country][code]:
                raise ValueError("The e-Nabavke status differs from the record.")
            return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                    "case_binding": (reference, binding),
                    "items": [{"id": f"ejn:{reference}:1.{value}",
                               "subject": f"{reference} · {observation['status']}",
                               "received_at": datetime.now(timezone.utc).isoformat()}]}
        if country in SEQUENCED_SOURCES:
            from public_case_watch import sequenced_event

            if country == "hk" and "history" in status:
                from public_case_watch import status_code

                history = status["history"]
                if not isinstance(history, list) or not history:
                    raise ValueError("Expected a nonempty TPB history.")
                items = []
                observed = datetime.now(timezone.utc).isoformat()
                for meeting in history:
                    if not isinstance(meeting, dict) or meeting.get("status") not in PUBLIC_STATES["hk"].values():
                        raise ValueError("Invalid TPB decision.")
                    label = meeting["status"]
                    value = f"1.{status_code(label)}.{meeting.get('decision_date')}.{meeting.get('section')}"
                    sequenced_event(country, value)
                    items.append({"id": f"tpb:{reference}:{value}", "subject": f"{reference} · {label}",
                                  "received_at": observed})
                if status_code(label) != code or meeting["decision_date"] != status.get("decision_date"):
                    raise ValueError("The latest TPB decision does not match the history.")
                return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                        "case_binding": (reference, binding), "items": items, "planning_history": True}
            if country == "lu":
                from public_case_watch import petition_observation

                value = "1." + petition_observation(code, status)
            elif country in ("sm", "bn"):
                field = "decision_date" if country == "bn" else "publication_date"
                value = f"1.{status.get(field)}.{status.get('pdf_sha256')}"
            else:
                value = f"1.{code}.{status.get('decision_date')}"
            sequenced_event(country, value)
            return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                    "case_binding": (reference, binding),
                    "items": [{"id": f"{SEQUENCED_SOURCES[country]}:{reference}:{value}",
                               "subject": f"{reference} · {PUBLIC_STATES[country][code]}",
                               "received_at": datetime.now(timezone.utc).isoformat()}]}
        if country == "be":
            from public_case_watch import be_event

            stamp = status["notification_date"]
            value = f"1.{code}.{stamp if stamp is not None else 'none'}"
            if be_event(value)["notification_date"] != stamp:
                raise ValueError("Invalid Brussels notification date.")
            return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                    "case_binding": (reference, binding),
                    "items": [{"id": f"openpermits:{reference}:{value}",
                               "subject": f"{reference} · {PUBLIC_STATES[country][code]}",
                               "received_at": datetime.now(timezone.utc).isoformat()}]}
        if country == "mz":
            from public_case_watch import mz_snapshot

            value = mz_snapshot(status.get("register_edition"), status.get("licence_rows"))
            return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                    "case_binding": (reference, binding),
                    "items": [{"id": f"intic:{reference}:1.{value}",
                               "subject": f"{reference} · {PUBLIC_STATES[country][code]}",
                               "received_at": datetime.now(timezone.utc).isoformat()}]}
        if country == "gw":
            from public_case_watch import gw_observation

            value = status.get("procurement")
            observation = gw_observation(value)
            if observation["status"] != PUBLIC_STATES[country][code]:
                raise ValueError("The procurement status differs from the procurement details.")
            return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                    "case_binding": (reference, binding),
                    "items": [{"id": f"dgcp:{reference}:1.{value}",
                               "subject": f"{reference} · {observation['status']}",
                               "received_at": datetime.now(timezone.utc).isoformat()}]}
        if country == "ni":
            from public_case_watch import ni_observation

            value = status.get("publication")
            observation = ni_observation(value)
            if observation["status"] != PUBLIC_STATES[country][code]:
                raise ValueError("The notice status differs from the publication details.")
            return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                    "case_binding": (reference, binding),
                    "items": [{"id": f"la-gaceta:{reference}:1.{value}",
                               "subject": f"{reference} · {observation['status']}",
                               "received_at": datetime.now(timezone.utc).isoformat()}]}
        if country == "lb":
            from public_case_watch import LB_STATES, lb_observation

            history = status.get("published_history")
            if not isinstance(history, list) or not 1 <= len(history) <= len(LB_STATES):
                raise ValueError("Expected the selected lot's published award and optional signing.")
            items = []
            observed_at = datetime.now(timezone.utc).isoformat()
            for stage, row in zip(LB_STATES, history):
                if not isinstance(row, dict):
                    raise ValueError("Invalid Lebanon procurement stage.")
                event = f"{stage}.{row.get('date')}"
                confirmed = lb_observation(event)
                if row != confirmed:
                    raise ValueError("The award and signing stages must match their published dates.")
                items.append({"id": f"lb-ppa:{reference}:{event}", "subject": f"{reference} · {confirmed['status']}",
                              "received_at": observed_at})
            if PUBLIC_STATES[country][code] != history[-1]["status"]:
                raise ValueError("The latest lot status does not match the published history.")
            return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                    "case_binding": (reference, binding), "items": items}
        if country == "sl":
            signed = sl_signed_on(status.get("contract_signed_on"))
            return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                    "case_binding": (reference, binding),
                    "items": [{"id": f"nppa-contract:{reference}:{signed}", "subject": f"{reference} · {SL_SIGNED}",
                               "received_at": datetime.now(timezone.utc).isoformat()}]}
        if country == "ad":
            from public_case_watch import AD_STATES, ad_observation

            history = status.get("published_history")
            if not isinstance(history, list) or not 1 <= len(history) <= 2:
                raise ValueError("Expected the selected complaint's published report history.")
            codes = {label: key for key, label in AD_STATES.items()}
            items = []
            previous = 0
            observed_at = datetime.now(timezone.utc).isoformat()
            for row in history:
                if not isinstance(row, dict):
                    raise ValueError("Invalid complaint report entry.")
                value = f"{row.get('report_year')}.{codes.get(row.get('status'))}"
                checked = ad_observation(value)
                if row != checked or checked["report_year"] <= previous:
                    raise ValueError("Expected distinct report years in ascending order.")
                previous = checked["report_year"]
                items.append({"id": f"raonador:{reference}:{value}",
                              "subject": f"{reference} · {checked['report_year']} · {checked['status']}",
                              "received_at": observed_at})
            if PUBLIC_STATES[country][code] != history[-1]["status"]:
                raise ValueError("The latest report and complaint outcome disagree.")
            return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                    "case_binding": (reference, binding), "items": items}
        if country == "vc":
            category = next(key for key, label in VC_INSURANCE.items() if label == PUBLIC_STATES["vc"][code])
            start, end = status.get("licence_period_start"), status.get("licence_period_end")
            year = start[:4] if isinstance(start, str) else ""
            if vc_period(year) != {"licence_period_start": start, "licence_period_end": end}:
                raise ValueError("Core returned an invalid FSA licence term.")
            return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                    "case_binding": (reference, binding),
                    "items": [{"id": f"vc-{category}:{reference}:{year}", "subject": f"{reference} · {VC_INSURANCE[category]}",
                               "received_at": datetime.now(timezone.utc).isoformat()}]}
        if country in ("by", "bf", "gd", "sc", "sn"):
            if country == "by":
                value = status.get("registration_date")
                observation, prefix = by_registration(value), "grp-taxpayer"
            elif country == "bf":
                value = status.get("approval_date")
                observation, prefix = bf_observation(value), "dgi-sfe"
            elif country == "gd":
                basis = next(k for k, label in GD_STATES.items() if PUBLIC_STATES[country][code] == label)
                field = "registration_expired_on" if basis == "expired" else "cancellation_effective_on"
                if {"registration_expired_on", "cancellation_effective_on"}.intersection(status) != {field}:
                    raise ValueError("The GARFIN disposition must have its matching registration event.")
                value = f"{basis}.{status.get(field)}.{status.get('notice_dated_on')}"
                observation, prefix = gd_observation(value), "garfin-broker"
            elif country == "sn":
                value = f"{status.get('filing_received_on')}.{status.get('decision_date')}"
                observation, prefix = sn_observation(value), "arcop-appeal"
            else:
                value = f"{status.get('surrender_effective_on')}.{status.get('notice_published_on')}"
                observation, prefix = sc_observation(value), "fsa-dealer"
            return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                    "case_binding": (reference, binding),
                    "items": [{"id": f"{prefix}:{reference}:{value}", "subject": f"{reference} · {observation['status']}",
                               "received_at": datetime.now(timezone.utc).isoformat()}]}
        if country == "az":
            event = next(k for k, label in AZ_STATES.items() if label == PUBLIC_STATES[country][code])
            field = "licence_issue_date" if event == "issued" else "licence_revocation_date"
            value = f"{event}.{status.get(field)}"
            observation = az_observation(value)
            return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                    "case_binding": (reference, binding),
                    "items": [{"id": f"cbar-licence:{reference}:{value}", "subject": f"{reference} · {observation['status']}",
                               "received_at": datetime.now(timezone.utc).isoformat()}]}
        if country == "mh":
            key = mh_report_key(status.get("existence_date"), status.get("report_as_of"))
            return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                    "case_binding": (reference, binding),
                    "items": [{"id": f"rmi-report:{reference}:{key}", "subject": f"{reference} · {MH_ACTIVE}",
                               "received_at": datetime.now(timezone.utc).isoformat()}]}
        if country in ("sz", "tl"):
            notice = (tl_publication if country == "tl" else sz_publication)(status.get("notice_published_on"))
            prefix = "bctl-grant" if country == "tl" else "esppra-intention"
            value = notice["notice_published_on"]
            return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                    "case_binding": (reference, binding),
                    "items": [{"id": f"{prefix}:{reference}:{value}", "subject": f"{reference} · {notice['status']}",
                               "received_at": datetime.now(timezone.utc).isoformat()}]}
        if country == "uz":
            reason = next(k for k, label in UZ_REISSUE.items() if label == PUBLIC_STATES[country][code])
            value = f"{reason}.{status.get('order_date')}.{status.get('licence_issue_date')}"
            event = uz_observation(value)
            return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                    "case_binding": (reference, binding),
                    "items": [{"id": f"napp-reissue:{reference}:{value}", "subject": f"{reference} · {event['status']}",
                               "received_at": datetime.now(timezone.utc).isoformat()}]}
        if country == "lr":
            from public_case_watch import status_code

            if code != status_code(LIBERIA_AWARD):
                raise ValueError("Expected a PPCC supplier award.")
            key = liberia_observation_key(status.get("award_at"), status.get("package_published_at"))
            return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                    "case_binding": (reference, binding),
                    "items": [{"id": f"ppcc-award:{reference}:{key}", "subject": f"{reference} · {LIBERIA_AWARD}",
                               "received_at": datetime.now(timezone.utc).isoformat()}]}
        if country == "lc":
            business = status.get("business_class")
            observation = lc_observation(business)
            subject = f"{reference} · {observation['status']} · {observation['class_of_business']}"
            return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                    "case_binding": (reference, binding),
                    "items": [{"id": f"fsra:{reference}:{business}", "subject": subject,
                               "received_at": datetime.now(timezone.utc).isoformat()}]}
        if country == "li":
            kind = next(k for k, label in LI_TRUST.items() if label == PUBLIC_STATES[country][code])
            value = f"{kind}.{status.get('licence_change_date')}.{status.get('report_as_of')}"
            selected = li_trust_observation(value)
            return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                    "case_binding": (reference, binding),
                    "items": [{"id": f"fma-trust:{reference}:{value}", "subject": f"{reference} · {selected['status']}",
                               "received_at": datetime.now(timezone.utc).isoformat()}]}
        if country == "kg":
            dates = f"{status.get('award_date')}.{status.get('compiled_release_date')}"
            kg_award_dates(dates)
            return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                    "case_binding": (reference, binding),
                    "items": [{"id": f"kg-award:{reference}:{dates}", "subject": f"{reference} · {KG_AWARD}",
                               "received_at": datetime.now(timezone.utc).isoformat()}]}
        if country == "bs":
            kind = next(k for k, label in BS_STATES.items() if label == PUBLIC_STATES[country][code])
            value = f"{kind}.{status.get('register_as_of')}"
            selected = bs_observation(value)
            return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                    "case_binding": (reference, binding),
                    "items": [{"id": f"cbob:{reference}:{value}", "subject": f"{reference} · {selected['status']}",
                               "received_at": datetime.now(timezone.utc).isoformat()}]}
        if country == "xk":
            day = status.get("award_date")
            if not isinstance(day, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day):
                raise ValueError("Expected the calendar date on the selected PPRC award record.")
            datetime.strptime(day, "%Y-%m-%d")
            return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                    "case_binding": (reference, binding),
                    "items": [{"id": f"pprc-award:{reference}:{day}", "subject": f"{reference} · {KOSOVO_AWARD}",
                               "received_at": datetime.now(timezone.utc).isoformat()}]}
        if country == "la":
            dates = f"{status.get('authorization_date')}.{status.get('expiry_date')}"
            laoreg_dates(dates)
            return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                    "case_binding": (reference, binding),
                    "items": [{"id": f"laoreg:{reference}:{dates}", "subject": f"{reference} · {LAOREG_LISTED}",
                               "received_at": datetime.now(timezone.utc).isoformat()}]}
        if country == "bd":
            dates = f"{status.get('notification_date')}.{status.get('contract_signing_date')}"
            bppa_dates(dates)
            return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                    "case_binding": (reference, binding),
                    "items": [{"id": f"bppa:{reference}:{dates}", "subject": f"{reference} · {BANGLADESH_AWARD}",
                               "received_at": datetime.now(timezone.utc).isoformat()}]}
        return {"schema": 1, "country": country, "organization": organization, "environment": "prod",
                "case_binding": (reference, binding),
                "items": [{"id": f"watch:{reference}:{code}", "subject": f"{reference} · {PUBLIC_STATES[country][code]}",
                           "received_at": datetime.now(timezone.utc).isoformat()}]}
    if ksef_buyer:
        binding = status.get("binding")
        if (status.get("country") != "pl" or status.get("kind") != "KSeF TEST buyer invoice"
                or status.get("environment") != "test" or status.get("state") != PL_BUYER_STATE
                or status.get("source") != PL_BUYER_SOURCE or status.get("events") != []
                or not isinstance(binding, str) or not re.fullmatch(r"[0-9a-f]{64}", binding)):
            raise ValueError("Core did not confirm the selected invoice was retrieved as the KSeF TEST buyer.")
        return {"schema": 1, "country": "pl", "organization": organization, "environment": "test",
                "case_binding": (reference, binding),
                "items": [{"id": f"ksef-buyer:{reference}:available", "subject": f"{reference} · {PL_BUYER_STATE}",
                           "received_at": datetime.now(timezone.utc).isoformat()}]}
    if country == "pl":
        if (environment != "test" or status.get("environment") != "TEST" or status.get("form") != "FA(3)"
                or status.get("state") != "acknowledged" or status.get("operation") != reference
                or not isinstance(status.get("completed_utc"), str)):
            raise ValueError("This KSeF TEST operation has no matched UPO receipt.")
        stamp = datetime.fromisoformat(status["completed_utc"])
        if stamp.utcoffset() is None:
            raise ValueError("The KSeF observation requires a time zone.")
        items = [{"id": f"receipt:{reference}:upo-matched", "subject": f"{reference} · Invoice receipt matched",
                  "received_at": stamp.astimezone(timezone.utc).isoformat()}]
    elif country in ("gb", "ca"):
        state = status.get("state")
        if (status.get("kind") != "delivery" or not isinstance(state, str)
                or not re.fullmatch(r"[a-z][a-z-]{0,39}", state)):
            raise ValueError("Core returned an invalid Notify delivery status.")
        items = [{"id": f"notify:{reference}:{state}", "subject": f"Notify delivery · {reference} · {state}",
                  "received_at": datetime.now(timezone.utc).isoformat()}]
    elif country == "md":
        state = status.get("state")
        allowed = {"Pending", "Resolving", "Sending", "Sent", "Delivered", "Read", "Cancelling", "Cancelled", "Failed"}
        if (environment != "test" or status.get("kind") != "MNotify TEST notification"
                or not isinstance(state, str) or state not in allowed):
            raise ValueError("Core returned an invalid MNotify TEST status.")
        wire_state = state.casefold()
        items = [{"id": f"notify:{reference}:{wire_state}", "subject": f"Notify delivery · {reference} · {wire_state}",
                  "received_at": datetime.now(timezone.utc).isoformat()}]
    else:
        expected = TEST_MILESTONES.get(country)
        if expected and (status.get("kind") != expected[0]
                         or status.get("environment") != "test" or environment != "test"):
            raise ValueError("Use a matching record from the configured test service.")
        if not isinstance(status.get("events"), list):
            raise ValueError("Core returned an invalid milestone list.")
        if country == "no" and len(status["events"]) > 1:
            raise ValueError("Expected a single TT02 correspondence publication.")
        if country == "cg" and len(status["events"]) != 1:
            raise ValueError("SFEC must return one matched certification.")
        if country == "it" and len(status["events"]) != 1:
            raise ValueError("App IO must return exactly one message creation.")
        items = []
        for event in status["events"]:
            if not isinstance(event, dict) or not isinstance(event.get("timestamp"), str):
                raise ValueError("The provider event has no timestamp.")
            label = event.get("type")
            if country == "ua" and label not in ("Complaint submitted", "Complaint decision recorded",
                                                  "Complaint cancellation recorded"):
                raise ValueError("Unrecognized Prozorro complaint milestone.")
            if expected and label != expected[1]:
                raise ValueError("The milestone does not match the selected test service.")
            if not isinstance(label, str) or not re.fullmatch(r"[A-Za-z][A-Za-z :\-]{0,79}", label):
                raise ValueError("The provider event has an invalid label.")
            when = datetime.fromisoformat(event["timestamp"])
            if when.utcoffset() is None:
                raise ValueError("The provider event requires a time zone.")
            stamp = when.astimezone(timezone.utc).isoformat()
            digest = hashlib.sha256(f"{reference}|{label}|{stamp}".encode()).hexdigest()
            items.append({"id": f"event:{reference}:{digest}", "subject": f"{reference} · {label}",
                          "received_at": stamp})
    snapshot = {"schema": 1, "country": country, "organization": organization,
                "environment": environment, "items": items}
    if country in PILOT_ALIASES and (not isinstance(status.get("binding"), str)
                            or not re.fullmatch(r"[0-9a-f]{64}", status["binding"])):
        raise ValueError("Expected a matching sandbox pilot record.")
    if country in PILOT_ALIASES or country == "ua":
        snapshot["case_binding"] = (reference, status["binding"])
    return snapshot


def read_snapshot(path):
    raw = sys.stdin.buffer.read() if path == "-" else Path(path).read_bytes()
    data = json.loads(raw.decode("utf-8-sig"))
    try:
        country, organization, environment = (data[key] for key in ("country", "organization", "environment"))
        if (data.get("service") == mdex.SERVICE
                or any(isinstance(item, dict) and str(item.get("id", "")).startswith("mdex:") for item in data["items"])):
            raise ValueError("Use --mdex to read the matched TEST voyage receipt from local Core.")
        if data.get("service") == madrid.SERVICE:
            raise ValueError("Use --madrid to record published actions from local Core.")
        if data.get("service") == "vies":
            raise ValueError("Use --vies to record an explicit counterparty check from local Core.")
        if data.get("service") == etenders.LIVE:
            raise ValueError("Read live Treasury observations through Core using --public-case za.")
        if data.get("service") == etenders.SERVICE:
            raise ValueError("Use --za-monthly to import an original Treasury file.")
        if country in ("ir", "ls"):
            raise ValueError(f"Read the selected invoice through --provider-events {country}.")
        if country == "np" and (environment not in ("test", "prod") or data.get("environment_source") != "operator-declared"):
            raise ValueError("A CBMS receipt needs the operator's environment declaration.")
        if (type(data["schema"]) is not int or data["schema"] != 1 or
                not re.fullmatch(r"[a-z]{2}", country) or
                not ORGANIZATION.fullmatch(organization) or
                country in POST_RECEIPT_ENVIRONMENTS and environment != POST_RECEIPT_ENVIRONMENTS[country] or
                environment not in ("demo", "test", "prod") or not isinstance(data["items"], list)):
            raise ValueError("Invalid snapshot context.")
        if country in PUBLIC_COUNTRIES and country != "sg" and environment != "demo" and (country != "fi" or environment == "prod"):
            raise ValueError("Read public register observations with --public-case.")
        if country in ("bj", "cd", "cy") or country in PILOT_ALIASES and environment != "demo":
            raise ValueError("Use --provider-events with the fixed alias of the sandbox pilot.")
        if country == "pl" and "case_binding" in data:
            raise ValueError("Use --provider-events pl to read a buyer invoice through Core.")
        if country == "jp" and environment != "demo":
            raise ValueError("Use --provider-events jp for a matched verification application notice.")
        if country == "bg":
            raise ValueError("Read the confirmed SSeV TEST message using --provider-events bg.")
        if country in ("ws", "vu"):
            raise ValueError("Use --provider-events with the country's sandbox receipt mapping in Core.")
        if country == "pt":
            raise ValueError("Use --provider-events pt to observe the FE-AP preproduction invoice.")
        if country == "gr":
            raise ValueError("Use --provider-events gr to observe the development invoice recorded by AADE.")
        if country == "ro":
            raise ValueError("Use --provider-events ro to observe the matched ANAF TEST invoice.")
        if country == "pe":
            raise ValueError("Use --provider-events pe to read a matched BETA summary receipt.")
        if country == "ne":
            raise ValueError("Read the selected Niger SECeF device receipt through local Core.")
        if country == "tn":
            raise ValueError("Use --provider-events tn for a retained TTN response.")
        if country == "rw":
            raise ValueError("Read the matched Rwanda VSDC receipt through local Core.")
        if country == "bo":
            raise ValueError("Read the SIAT batch using --provider-events bo.")
        if country == "hu":
            raise ValueError("Read NAV processing observations with --provider-events hu.")
        if country in ("la", "ae", "cn", "bt", "ki", "gh", "ma", "mn", "mo", "ng", "pg", "sb", "to", "vc", "lr", "xk", "kg", "bs", "li", "kw", "uz", "sz", "lc", "az", "mh", "sc", "gm", "ir", "ls", "kh", "tl", "sn", "by", "bf", "gd", "us", "ad", "et", "dj", "ba", *SEQUENCED_SOURCES, "be", "mz", "cm", "ss", "gw", "ni", "lb", "sl", *WIPO_CASES):
            raise ValueError(f"Read the selected public record using --public-case {country}.")
        if country == "kr":
            raise ValueError("Read a KIPRISPlus document with --provider-events kr.")
        if country == "rs" and environment != "demo":
            raise ValueError("Use --provider-events rs for SEF demo invoice changes.")
        if country == "ua":
            raise ValueError("Read published complaint milestones with --provider-events ua.")
        if country == "za":
            binding = data.get("case_binding")
            if (not isinstance(binding, list) or len(binding) != 2
                    or not all(isinstance(v, str) for v in binding)
                    or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,31}", binding[0])
                    or not re.fullmatch(r"[0-9a-f]{64}", binding[1]) or len(data["items"]) != 1):
                raise ValueError("Expected one locally bound Treasury observation.")
            item = data["items"][0]
            if (item["id"] != f"receipt:{binding[0]}:{ZA_CODE}"
                    or item["subject"] != f"{binding[0]} · {ZA_LABEL}"):
                raise ValueError("Invalid Treasury award observation.")
        for item in data["items"]:
            if any(not isinstance(item[key], str) or not item[key].strip()
                   for key in ("id", "subject", "received_at")):
                raise ValueError("Each item requires id, subject and received_at.")
            if country == "sg" and ("case_binding" in data or item["id"].startswith("gebiz:")):
                raise ValueError("Read GeBIZ observations through Core using --public-case sg.")
            if country in PUBLIC_COUNTRIES and item["id"].startswith("watch:"):
                raise ValueError("Read public register observations with --public-case.")
            if country == "pl" and item["id"].startswith("ksef-buyer:"):
                raise ValueError("Read buyer invoice observations through Core using --provider-events pl.")
            if country == "gb" and item["id"].startswith("vat:"):
                raise ValueError("Read a matched VAT receipt through Core using --hmrc-vat-receipt.")
            if country == "np":
                match = re.fullmatch(r"receipt:([a-z0-9][a-z0-9_-]{0,31}):([a-z-]+)", item["id"])
                if (not match or match[2] not in CBMS_BILL_OUTCOMES
                        or item["subject"] != f"{match[1]} · {CBMS_BILL_OUTCOMES[match[2]]}"):
                    raise ValueError("Invalid CBMS bill observation.")
            try:
                timestamp = datetime.fromisoformat(item["received_at"])
            except ValueError:
                raise ValueError("Invalid observation timestamp.") from None
            if timestamp.tzinfo is None:
                raise ValueError("received_at requires a time zone.")
    except (KeyError, TypeError) as error:
        raise ValueError("Invalid snapshot document.") from error
    return data


def single_case_binding(connection, country):
    from public_case_watch import fixed_alias

    rows = connection.execute("SELECT alias, binding FROM public_cases LIMIT 2").fetchall()
    if (len(rows) != 1 or not fixed_alias(rows[0][0]) or country in PILOT_ALIASES and rows[0][0] != PILOT_ALIASES[country]
            or not isinstance(rows[0][1], str)
            or not re.fullmatch(r"[0-9a-f]{64}", rows[0][1])):
        raise ValueError("The Bell database has no unique case binding for this provider.")
    return list(rows[0]) if country in ("pl", "ws", "vu", "bd", "bg", "bh", "bo", "gr", "hu", "jp", "pe", "ph", "pt", "ro", "rs", "rw", "tn", "ne", "kr", "la", "ae", "cn", "bt", "ki", "gh", "ma", "mn", "mo", "ng", "pg", "sb", "to", "vc", "lr", "xk", "kg", "bs", "li", "kw", "uz", "sz", "lc", "az", "mh", "sc", "gm", "ir", "ls", "kh", "tl", "sn", "by", "bf", "gd", "us", "ad", "et", "sg", "dj", "ba", *SEQUENCED_SOURCES, "be", "mz", "cm", "ss", "gw", "ni", "lb", "sl", *WIPO_CASES) else rows[0][1]


def iran_environment_source(environment, source):
    if (source == "operator-declared" and environment in ("specimen", "test", "prod")
            or source == "provider-endpoint" and environment == "prod"):
        return source
    raise ValueError("Invalid source for the Iranian invoice environment.")


def iran_archive_source(connection, environment):
    table = connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='ir_observation_source'").fetchone()
    if table is None:
        # Older archives could only be created from operator-declared captures.
        return iran_environment_source(environment, "operator-declared")
    rows = connection.execute("SELECT DISTINCT source FROM messages LEFT JOIN ir_observation_source "
                              "ON messages.id = message_id LIMIT 2").fetchall()
    if len(rows) != 1 or rows[0][0] is None:
        raise ValueError("The Iranian invoice archive is missing its original observation source.")
    return iran_environment_source(environment, rows[0][0])


def has_buyer_binding(connection):
    # Older Polish sender archives have no case-binding table.
    return connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='public_cases'").fetchone() is not None


def planning_changes(connection, alias, items):
    from public_case_watch import hk_event

    previous = {}
    sequence = 0
    for row in connection.execute("SELECT id FROM messages ORDER BY rowid"):
        event = hk_event(row[0].rsplit(":", 1)[1])
        if "section" not in event:
            raise ValueError("Use a separate archive for TPB history.")
        previous[event["decision_date"], event["section"]] = event["status"]
        sequence = event["sequence"]
    seen = set()
    changes = []
    for key, subject, observed in items:
        prefix, value = key.rsplit(":", 1)
        event = hk_event(value)
        if (prefix != f"tpb:{alias}" or event["sequence"] != 1 or "section" not in event
                or subject != f"{alias} · {event['status']}"):
            raise ValueError("Invalid TPB meeting.")
        meeting = event["decision_date"], event["section"]
        if meeting in seen:
            raise ValueError("Duplicate TPB meeting.")
        seen.add(meeting)
        if previous.get(meeting) != event["status"]:
            sequence += 1
            changes.append((f"{prefix}:{sequence}.{value.partition('.')[2]}", subject, observed))
    if not seen or previous.keys() - seen:
        raise ValueError("Incomplete TPB history. Check the selected quarters.")
    return changes


def ingest(db, snapshot):
    scope = tuple(snapshot[key] for key in ("country", "organization", "environment"))
    with closing(sqlite3.connect(db, isolation_level=None)) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("BEGIN IMMEDIATE")
        connection.execute("CREATE TABLE IF NOT EXISTS context (id INTEGER PRIMARY KEY CHECK(id = 1), country, organization, environment)")
        new_context = connection.execute("INSERT OR IGNORE INTO context VALUES (1, ?, ?, ?)", scope).rowcount
        stored = connection.execute("SELECT country, organization, environment FROM context").fetchone()
        if tuple(stored) != scope:
            raise ValueError("The archive belongs to a different country, organization or environment.")
        if snapshot.get("service") == madrid.SERVICE:
            report = madrid.save(connection, snapshot, new_context)
            connection.commit()
            return report
        if not new_context and madrid.has_archive(connection):
            raise ValueError("Use a separate database for Madrid and other country services.")
        connection.execute("CREATE TABLE IF NOT EXISTS messages (id TEXT PRIMARY KEY, subject TEXT NOT NULL, received_at TEXT NOT NULL)")
        items = [(item["id"], item["subject"], item["received_at"]) for item in snapshot["items"]]
        if scope[0] == "za":
            live = snapshot.get("service") == etenders.LIVE
            if not new_context and live != bool(connection.execute(
                    "SELECT 1 FROM sqlite_master WHERE name = 'za_live'").fetchone()):
                raise ValueError("Use separate archives for live and imported eTenders observations.")
            if live:
                result = etenders.save_live(connection, snapshot, new_context)
                connection.commit()
                return result
            monthly = snapshot.get("service") == etenders.SERVICE
            if new_context and monthly:
                connection.execute("CREATE TABLE za_monthly (id INTEGER PRIMARY KEY)")
            elif not new_context and monthly != bool(etenders.has_archive(connection)):
                raise ValueError("Use separate archives for eTenders monthly observations and selected awards.")
            if monthly:
                items.extend(etenders.contract_events(connection, snapshot))
        if snapshot.get("service") == mdex.SERVICE:
            report = mdex.save(connection, snapshot, new_context)
            connection.commit()
            return report
        if not new_context and mdex.has_archive(connection):
            raise ValueError("Use a separate database for MDEX and other country services.")
        if snapshot.get("service") == "vies":
            report = vies.save(connection, snapshot, new_context)
            connection.commit()
            return report
        if not new_context and vies.has_archive(connection):
            raise ValueError("Use a separate database for VIES and other country services.")
        if scope[0] == "np":
            if snapshot.get("environment_source") != "operator-declared":
                raise ValueError("A CBMS receipt needs the operator's environment declaration.")
            connection.execute("CREATE TABLE IF NOT EXISTS cbms_profile (source TEXT PRIMARY KEY CHECK(source = 'operator-declared'))")
            connection.execute("INSERT OR IGNORE INTO cbms_profile (source) VALUES (?)", (snapshot["environment_source"],))
        pl_buyer = scope[0] == "pl" and "case_binding" in snapshot
        gebiz = scope[0] == "sg" and "case_binding" in snapshot
        if scope[0] == "sg" and not new_context and gebiz != has_buyer_binding(connection):
            raise ValueError("Use separate archives for GeBIZ and InvoiceNow.")
        if scope[0] == "pl" and not new_context and pl_buyer != has_buyer_binding(connection):
            raise ValueError("Use separate archives for KSeF sender receipts and buyer observations.")
        single_case = pl_buyer or scope[0] in ("ne", "bd", "bh", "kr", "la", "ae", "cn", "bt", "ki", "gh", "ma", "mn", "mo", "ng", "pg", "sb", "to", "vc", "lr", "xk", "kg", "bs", "li", "kw", "uz", "sz", "lc", "az", "mh", "sc", "gm", "ir", "ls", "kh", "tl", "sn", "by", "bf", "gd", "us", "ad", "et", "dj", "ba", *SEQUENCED_SOURCES, "be", "mz", "cm", "ss", "gw", "ni", "lb", "sl", *WIPO_CASES) or scope[0] in (*PILOT_ALIASES, "ws", "vu", "bg", "bo", "gr", "hu", "jp", "pe", "ph", "pt", "ro", "rs", "rw", "tn") and scope[2] == "test"
        single_case = single_case or gebiz
        public_case = scope[0] in (*PUBLIC_COUNTRIES, "ua", "za") and scope[0] != "sg" and scope[2] == "prod"
        if single_case or (public_case and snapshot.get("service") != etenders.SERVICE):
            alias, binding = snapshot["case_binding"]
            connection.execute("CREATE TABLE IF NOT EXISTS public_cases (alias TEXT PRIMARY KEY, binding TEXT NOT NULL)")
            if single_case and connection.execute("SELECT 1 FROM messages LIMIT 1").fetchone():
                single_case_binding(connection, scope[0])
            connection.execute("INSERT OR IGNORE INTO public_cases VALUES (?, ?)", (alias, binding))
            existing = connection.execute("SELECT binding FROM public_cases WHERE alias = ?", (alias,)).fetchone()
            if existing[0] != binding:
                raise ValueError("This alias already tracks a different record in this archive.")
            if single_case:
                binding = single_case_binding(connection, scope[0])
        if scope[0] == "no" and single_case:
            known = connection.execute("SELECT id FROM messages LIMIT 1").fetchone()
            if len(items) > 1 or known and (not items or known[0] != items[0][0]):
                raise ValueError("The TT02 publication changed in the provider feed.")
        if scope[0] in ("bj", "cd", "cy", "it", "cg") and single_case:
            known = connection.execute("SELECT id FROM messages LIMIT 1").fetchone()
            if len(items) != 1 or known and known[0] != items[0][0]:
                raise ValueError("The sandbox milestone or its provider time changed.")
        if scope[0] == "ir":
            iran_source = iran_environment_source(scope[2], snapshot.get("environment_source"))
        if scope[0] == "ls":
            from public_case_watch import LS_ACK, LS_SPECIMEN, status_code

            expected = LS_SPECIMEN if scope[2] == "specimen" else LS_ACK
            alias = snapshot["case_binding"][0]
            if (scope[2] not in ("specimen", "test", "prod") or snapshot.get("environment_source") != "operator-declared"
                    or len(items) != 1 or items[0][:2] != (f"watch:{alias}:{status_code(expected)}", f"{alias} · {expected}")):
                raise ValueError("The receipt observation differs from its declared environment and alias.")
        if scope[0] == "ne" and snapshot.get("environment_source") != "operator-declared":
            raise ValueError("The MCF capture requires an explicit environment declaration.")
        if scope[0] in ("rw", "tn") and (scope[2] != "test" or snapshot.get("environment_source") != "operator-declared"):
            raise ValueError("The retained TEST files require an explicit environment declaration.")
        if scope[0] in ("bd", "kr", "rw", "ne", "tn"):
            known = connection.execute("SELECT id FROM messages LIMIT 1").fetchone()
            if len(items) != 1 or known and known[0] != items[0][0]:
                raise ValueError("The selected record changed. Review it before starting another archive.")
        if scope[0] in ("bg", "rs", "ws", "vu") and single_case:
            for key, subject, _ in items:
                known = connection.execute("SELECT subject FROM messages WHERE id = ?", (key,)).fetchone()
                if known and known[0] != subject:
                    raise ValueError("An existing event has conflicting provider evidence.")
        if gebiz:
            from public_case_watch import gebiz_event

            if scope[2] != "prod" or len(items) != 1:
                raise ValueError("Expected one GeBIZ observation.")
            key, subject, observed = items[0]
            prefix, event = key.rsplit(":", 1)
            saved = gebiz_event(event)
            if (prefix != f"gebiz:{alias}" or saved["sequence"] != 1
                    or subject != f"{alias} · {saved['status']}"):
                raise ValueError("Invalid GeBIZ snapshot.")
            previous = connection.execute("SELECT id FROM messages ORDER BY rowid DESC LIMIT 1").fetchone()
            if previous:
                last = gebiz_event(previous[0].rsplit(":", 1)[1])
                if ("row_id" in last["results"][0]) != ("row_id" in saved["results"][0]):
                    raise ValueError("GeBIZ filter and tender histories cannot be mixed.")
                if last["results"][0].keys() - saved["results"][0].keys():
                    raise ValueError("The GeBIZ snapshot is missing previously tracked fields.")
                if saved["results"] == last["results"]:
                    items = []
                else:
                    payload = event.partition(".")[2]
                    items = [(f"{prefix}:{last['sequence'] + 1}.{payload}", subject, observed)]
        if scope[0] == "dj":
            from public_case_watch import check_cnmp_identity, cnmp_event

            if scope[2] != "prod" or len(items) != 1:
                raise ValueError("Expected one public CNMP observation.")
            key, subject, observed = items[0]
            prefix, event = key.rsplit(":", 1)
            saved = cnmp_event(event)
            if (prefix != f"cnmp:{alias}" or saved["sequence"] != 1
                    or subject != f"{alias} · {saved['status']}"):
                raise ValueError("Invalid CNMP snapshot.")
            previous = connection.execute("SELECT id FROM messages ORDER BY rowid DESC LIMIT 1").fetchone()
            if previous:
                previous_prefix, last = previous[0].rsplit(":", 1)
                if previous_prefix != prefix:
                    raise ValueError("The CNMP archive contains a different alias.")
                prior = cnmp_event(last)
                check_cnmp_identity(prior, saved)
                record = event.split(".", 1)[1]
                sequence = prior["sequence"] + (record != last.split(".", 1)[1])
                items = [(f"{prefix}:{sequence}.{record}", subject, observed)]
        if scope[0] == "ba":
            from public_case_watch import ba_event

            if scope[2] != "prod" or len(items) != 1:
                raise ValueError("Expected one public e-Nabavke observation.")
            key, subject, observed = items[0]
            prefix, event = key.rsplit(":", 1)
            saved = ba_event(event)
            if (prefix != f"ejn:{alias}" or saved["sequence"] != 1
                    or subject != f"{alias} · {saved['status']}"):
                raise ValueError("Invalid e-Nabavke snapshot.")
            previous = connection.execute("SELECT id FROM messages ORDER BY rowid DESC LIMIT 1").fetchone()
            if previous:
                previous_prefix, last = previous[0].rsplit(":", 1)
                if previous_prefix != prefix:
                    raise ValueError("The e-Nabavke archive contains a different alias.")
                prior = ba_event(last)
                if (prior["record_id"], prior["status"]) != (saved["record_id"], saved["status"]):
                    raise ValueError("The e-Nabavke record changed identity.")
                record = event.split(".", 1)[1]
                sequence = prior["sequence"] + (record != last.split(".", 1)[1])
                items = [(f"{prefix}:{sequence}.{record}", subject, observed)]
        if scope[0] == "hk" and snapshot.get("planning_history"):
            if scope[2] != "prod":
                raise ValueError("Expected a public TPB history.")
            items = planning_changes(connection, alias, items)
        elif scope[0] in SEQUENCED_SOURCES:
            from public_case_watch import sequenced_event

            if scope[2] != "prod" or len(items) != 1:
                raise ValueError("Expected one public observation.")
            key, subject, observed = items[0]
            prefix, event = key.rsplit(":", 1)
            saved = sequenced_event(scope[0], event)
            if "section" in saved:
                raise ValueError("Expected a single quarterly decision.")
            if (prefix != f"{SEQUENCED_SOURCES[scope[0]]}:{alias}" or saved["sequence"] != 1
                    or subject != f"{alias} · {saved['status']}"):
                raise ValueError("Invalid public snapshot.")
            previous = connection.execute("SELECT id FROM messages ORDER BY rowid DESC LIMIT 1").fetchone()
            if previous:
                last = sequenced_event(scope[0], previous[0].rsplit(":", 1)[1])
                if all(saved[key] == last[key] for key in saved if key != "sequence"):
                    items = []
                else:
                    items = [(f"{prefix}:{last['sequence'] + 1}.{event.partition('.')[2]}", subject, observed)]
        if scope[0] == "be":
            from public_case_watch import be_event

            if scope[2] != "prod" or len(items) != 1:
                raise ValueError("Expected one Brussels permit observation.")
            key, subject, observed = items[0]
            prefix, event = key.rsplit(":", 1)
            saved = be_event(event)
            if (prefix != f"openpermits:{alias}" or saved["sequence"] != 1
                    or subject != f"{alias} · {saved['status']}"):
                raise ValueError("Invalid Brussels permit snapshot.")
            previous = connection.execute("SELECT id FROM messages ORDER BY rowid DESC LIMIT 1").fetchone()
            if previous:
                last = be_event(previous[0].rsplit(":", 1)[1])
                if (saved["status"], saved["notification_date"]) == (last["status"], last["notification_date"]):
                    items = []
                else:
                    items = [(f"{prefix}:{last['sequence'] + 1}.{event.partition('.')[2]}", subject, observed)]
        if scope[0] == "mz":
            from public_case_watch import mz_event

            if scope[2] != "prod" or len(items) != 1:
                raise ValueError("Expected one public INTIC observation.")
            key, subject, observed = items[0]
            prefix, event = key.rsplit(":", 1)
            saved = mz_event(event)
            if (prefix != f"intic:{alias}" or saved["sequence"] != 1
                    or subject != f"{alias} · {saved['status']}"):
                raise ValueError("Invalid INTIC snapshot.")
            # Compare the complete set of rows under the archive's write lock.
            previous = connection.execute("SELECT id FROM messages ORDER BY rowid DESC LIMIT 1").fetchone()
            if previous:
                last = mz_event(previous[0].rsplit(":", 1)[1])
                if saved["licence_rows"] == last["licence_rows"]:
                    items = []
                else:
                    payload = event.partition(".")[2]
                    items = [(f"{prefix}:{last['sequence'] + 1}.{payload}", subject, observed)]
        lr_tender = scope[0] == "lr" and items and items[0][0].startswith("ppcc-tender:")
        lr_supplier = scope[0] == "lr" and items and items[0][0].startswith("ppcc-supplier:")
        lr_buyer = scope[0] == "lr" and items and items[0][0].startswith("ppcc-buyer:")
        lr_buyer_awards = scope[0] == "lr" and items and items[0][0].startswith("ppcc-buyer-awards:")
        lr_decision = scope[0] == "lr" and items and items[0][0].startswith("ppcc-decision:")
        lr_history = lr_tender or lr_supplier or lr_buyer or lr_decision or lr_buyer_awards
        if scope[0] in ("gw", "ss", "cm") or lr_history:
            from public_case_watch import cm_changes, cm_event, gw_event, ss_event, liberia_tender_event

            source, parse = {"ss": ("ppdaa", ss_event), "gw": ("dgcp", gw_event),
                             "cm": ("armp", cm_event), "lr": ("ppcc-tender", liberia_tender_event)}[scope[0]]

            if lr_buyer:
                from public_case_watch import liberia_buyer_event
                source, parse = "ppcc-buyer", liberia_buyer_event
            if lr_decision:
                from public_case_watch import LIBERIA_DECISION, liberia_decision_event
                source, parse = "ppcc-decision", liberia_decision_event
            if lr_supplier:
                from public_case_watch import liberia_supplier_event
                source, parse = "ppcc-supplier", liberia_supplier_event
            if lr_buyer_awards:
                from public_case_watch import liberia_buyer_awards_event
                source, parse = "ppcc-buyer-awards", liberia_buyer_awards_event
            if scope[2] != "prod" or len(items) != 1:
                raise ValueError("Expected one public procurement observation.")
            key, subject, observed = items[0]
            prefix, event = key.rsplit(":", 1)
            saved = parse(event)
            if scope[0] == "ss" and "registration_number" in saved:
                number = saved["registration_number"]
                if binding[1] != hashlib.sha256(f"ss|{number}".encode()).hexdigest():
                    raise ValueError("The PPDAA registration does not match the binding.")
            if lr_tender and binding[1] != hashlib.sha256(f"lr|{saved['tender_id']}".encode()).hexdigest():
                raise ValueError("The PPCC tender does not match the binding.")
            if lr_buyer and binding[1] != hashlib.sha256(f"lr|{saved['query']}".encode()).hexdigest():
                raise ValueError("The PPCC buyer query does not match the binding.")
            if lr_supplier and binding[1] != hashlib.sha256(f"lr|supplier:{saved['supplier_id']}".encode()).hexdigest():
                raise ValueError("The PPCC supplier does not match the binding.")
            if lr_buyer_awards and binding[1] != hashlib.sha256(f"lr|buyer-awards:{saved['buyer_id']}".encode()).hexdigest():
                raise ValueError("The PPCC buyer awards do not match the binding.")
            if lr_decision and binding[1] != hashlib.sha256(f"lr|award:{saved['award_id']}".encode()).hexdigest():
                raise ValueError("The PPCC decision does not match the binding.")
            label = LIBERIA_DECISION if lr_decision else saved["status"]
            if (prefix != f"{source}:{alias}" or saved["sequence"] != 1
                    or subject != f"{alias} · {label}"):
                raise ValueError("Invalid procurement snapshot.")
            # Allocate the sequence under the write lock so a return to an earlier value is recorded.
            previous = connection.execute("SELECT id FROM messages ORDER BY rowid DESC LIMIT 1").fetchone()
            if previous:
                last = previous[0].rsplit(":", 1)[1]
                prior = parse(last)
                if lr_buyer_awards:
                    tenders = {row["id"]: row["tender_id"] for row in saved["awards"]}
                    for (message,) in connection.execute("SELECT id FROM messages"):
                        for row in parse(message.rsplit(":", 1)[1])["awards"]:
                            if row["id"] in tenders and tenders[row["id"]] != row["tender_id"]:
                                raise ValueError("The PPCC decision changed tender.")
                if lr_decision and prior["tender_id"] != saved["tender_id"]:
                    raise ValueError("The PPCC decision changed tender.")
                if lr_tender and prior["tender_id"] != saved["tender_id"]:
                    raise ValueError("The PPCC tender changed.")
                if lr_tender and prior["awards"] is not None and saved["awards"] is None:
                    raise ValueError("The PPCC tender snapshot is missing award data.")
                if lr_tender and prior["number_of_tenderers"] is not None and saved["number_of_tenderers"] is None:
                    raise ValueError("The PPCC tender snapshot is missing tender terms.")
                if lr_tender and "buyer" in prior and "buyer" not in saved:
                    raise ValueError("The PPCC tender snapshot is missing procurement details.")
                if lr_tender and "items" in prior and "items" not in saved:
                    raise ValueError("The PPCC tender snapshot is missing scope and items.")
                if lr_tender and "budget" in prior and "budget" not in saved:
                    raise ValueError("The PPCC tender snapshot is missing project budget fields.")
                if scope[0] == "ss" and prior.keys() != saved.keys():
                    raise ValueError("The PPDAA observation type changed.")
                if scope[0] == "ss" and prior.get("procurement_type") and not saved["procurement_type"]:
                    raise ValueError("The PPDAA tender snapshot is missing procurement details.")
                if scope[0] == "cm":
                    cm_changes(prior, saved)
                sequence = prior["sequence"]
                procurement = event.split(".", 1)[1]
                if procurement != last.split(".", 1)[1]:
                    sequence += 1
                items = [(f"{prefix}:{sequence}.{procurement}", subject, observed)]
        if scope[0] == "ni":
            from public_case_watch import ni_event

            if scope[2] != "prod" or len(items) != 1:
                raise ValueError("Expected one public La Gaceta observation.")
            key, subject, observed = items[0]
            prefix, event = key.rsplit(":", 1)
            saved = ni_event(event)
            if (prefix != f"la-gaceta:{alias}" or saved["sequence"] != 1
                    or subject != f"{alias} · {saved['status']}"):
                raise ValueError("Invalid La Gaceta snapshot.")
            # Allocate the sequence under the write lock so a return to an earlier value is recorded.
            previous = connection.execute("SELECT id FROM messages ORDER BY rowid DESC LIMIT 1").fetchone()
            if previous:
                last = previous[0].rsplit(":", 1)[1]
                sequence = ni_event(last)["sequence"]
                publication = event.split(".", 1)[1]
                if publication != last.split(".", 1)[1]:
                    sequence += 1
                items = [(f"{prefix}:{sequence}.{publication}", subject, observed)]
        if scope[0] == "lb" and single_case:
            existing = {row[0].rsplit(".", 1)[0]: row[0] for row in connection.execute("SELECT id FROM messages")}
            for key, _, _ in items:
                stage = key.rsplit(".", 1)[0]
                if existing.setdefault(stage, key) != key:
                    raise ValueError("A published Lebanon procurement stage conflicts with the first observation.")
        if scope[0] == "ad" and single_case:
            existing = {row[0].rsplit(".", 1)[0]: row[0] for row in connection.execute("SELECT id FROM messages")}
            for key, _, _ in items:
                year_key = key.rsplit(".", 1)[0]
                if existing.setdefault(year_key, key) != key:
                    raise ValueError("The archived complaint outcome changed within the same published edition.")
        if scope[0] == "ph" and single_case:
            known = connection.execute("SELECT id FROM messages LIMIT 1").fetchone()
            if len(items) > 1 or known and (not items or known[0] != items[0][0]):
                raise ValueError("A terminal EIS invoice result changed. Reconcile it with the Bureau.")
        if scope[0] in ("sl", *WIPO_CASES, "by", "bf", "gd", "ir", "ls", "sn", "tl", "mh", "sz", "bs", "kg", "lc", "li", "lr", "xk", "uz", "az", "sc") and single_case and not lr_history:
            known = connection.execute("SELECT id FROM messages LIMIT 1").fetchone()
            if len(items) != 1:
                raise ValueError("Expected one matched result per observation.")
            lifecycle = scope[0] == "ir" and items[0][0].split(":")[-1].startswith("invoice-lifecycle-")
            if known and known[0] != items[0][0] and not (lifecycle and known[0].split(":")[-1].startswith("invoice-lifecycle-")):
                raise ValueError("The observation conflicts with the original archived record.")
        if scope[0] == "pe" and items:
            previous = connection.execute("SELECT id FROM messages LIMIT 1").fetchone()
            if previous and previous[0] != items[0][0]:
                raise ValueError("The result or generation date changed for the selected SUNAT receipt.")
        if scope[0] == "pt" and single_case:
            previous = connection.execute("SELECT id FROM messages WHERE id IN (?, ?)",
                                          ("feap:my-feap-test:finished", "feap:my-feap-test:error")).fetchone()
            if previous and previous[0] != items[0][0]:
                raise ValueError("The processing outcome changed for the selected FE-AP request.")
        count_before = connection.total_changes
        connection.executemany("INSERT OR IGNORE INTO messages VALUES (?, ?, ?)", items)
        added = connection.total_changes - count_before
        if scope[0] == "ir":
            if added:
                connection.execute("CREATE TABLE IF NOT EXISTS ir_observation_source "
                                   "(message_id TEXT PRIMARY KEY NOT NULL REFERENCES messages(id), source TEXT NOT NULL)")
                connection.execute("INSERT INTO ir_observation_source (message_id, source) VALUES (?, ?)",
                                   (items[0][0], iran_source))
            iran_source = iran_archive_source(connection, scope[2])
        rows = [dict(row) for row in connection.execute("SELECT * FROM messages ORDER BY received_at DESC, id")]
        connection.commit()
    feed = {
        "schema": 1, "country": scope[0], "organization": scope[1],
        "environment": scope[2], "items": rows,
    }
    if single_case:
        feed["case_binding"] = binding
    feed.update(public_attribution(scope[0], scope[2], rows))
    if snapshot.get("service") == etenders.SERVICE:
        feed.update(etenders.ATTRIBUTION)
    if scope[0] == "ir":
        feed["environment_source"] = iran_source
    if scope[0] in ("ls", "rw", "ne", "tn"):
        feed["environment_source"] = "operator-declared"
    if scope[0] == "np":
        feed["environment_source"] = snapshot["environment_source"]
    return added, feed


def read_archive(db, limit):
    with closing(sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)) as connection:
        connection.row_factory = sqlite3.Row
        scope = connection.execute(
            "SELECT country, organization, environment FROM context WHERE id = 1"
        ).fetchone()
        if scope is None:
            raise ValueError("The archive has no organization context.")
        if madrid.has_archive(connection):
            return madrid.archive(connection, dict(scope), limit)
        rows = connection.execute(
            "SELECT id, subject, received_at FROM messages ORDER BY received_at DESC, id LIMIT ?", (limit,),
        ).fetchall()
        feed = {"schema": 1, **dict(scope), "items": [dict(row) for row in rows]}
        if scope["country"] == "za" and connection.execute(
                "SELECT 1 FROM sqlite_master WHERE name = 'za_live'").fetchone():
            return etenders.live_feed(connection, feed)
        if scope["country"] == "za" and etenders.has_archive(connection):
            return {**feed, **etenders.ATTRIBUTION}
        if mdex.has_archive(connection):
            return mdex.archive(connection, feed)
        if vies.has_archive(connection):
            return {**feed, "service": "vies", "case_binding": vies.read_binding(connection)}
        pl_buyer = scope["country"] == "pl" and has_buyer_binding(connection)
        if scope["country"] == "sg" and has_buyer_binding(connection):
            feed["case_binding"] = single_case_binding(connection, "sg")
        if pl_buyer or scope["country"] in ("ne", "bd", "bh", "kr", "la", "ae", "cn", "bt", "ki", "gh", "ma", "mn", "mo", "ng", "pg", "sb", "to", "vc", "lr", "xk", "kg", "bs", "li", "kw", "uz", "sz", "lc", "az", "mh", "sc", "gm", "ir", "ls", "kh", "tl", "sn", "by", "bf", "gd", "us", "ad", "et", "dj", "ba", *SEQUENCED_SOURCES, "be", "mz", "cm", "ss", "gw", "ni", "lb", "sl", *WIPO_CASES) or scope["country"] in (*PILOT_ALIASES, "ws", "vu", "bg", "bo", "gr", "hu", "jp", "pe", "ph", "pt", "ro", "rs", "rw", "tn") and scope["environment"] == "test":
            feed["case_binding"] = single_case_binding(connection, scope["country"])
        feed.update(public_attribution(scope["country"], scope["environment"], rows))
        if scope["country"] == "ir":
            feed["environment_source"] = iran_archive_source(connection, scope["environment"])
        if scope["country"] in ("ls", "rw", "ne", "tn"):
            feed["environment_source"] = "operator-declared"
        if scope["country"] == "np":
            profile = connection.execute("SELECT source FROM cbms_profile").fetchone()
            if profile is None or profile["source"] != "operator-declared":
                raise ValueError("Missing CBMS environment declaration.")
            feed["environment_source"] = profile["source"]
        return feed


def export(output, snapshot):
    with NamedTemporaryFile(dir=output.parent, mode="w", encoding="utf-8", delete=False) as temporary:
        path = Path(temporary.name)
        json.dump(snapshot, temporary, ensure_ascii=False, indent=2)
    try:
        path.replace(output)
    finally:
        path.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--input", help="Snapshot path or - for stdin.")
    mode.add_argument("--za-monthly", type=Path, help="Observe procurement, award and contract changes in Treasury monthly JSON.")
    mode.add_argument("--read", action="store_true", help="Read recent messages from an existing archive.")
    mode.add_argument("--madrid", metavar="OFFICE", help="Record published Madrid protection actions for one configured mark and office.")
    mode.add_argument("--mdex", choices=mdex.COUNTRIES, help="Record a retained CARICOM MDEX TEST voyage receipt.")
    mode.add_argument("--vies", choices=sorted(vies.ISSUERS),
                      help="Record one manual VIES check on an official TEST example or your own EU transaction counterparty.")
    mode.add_argument("--notify", choices=("gb", "ca", "md"), help="Observe one Notify delivery status through local Core.")
    mode.add_argument("--public-case", choices=(*PUBLIC_COUNTRIES, "za"),
                      help="Record the first observation of a fixed public case's published status.")
    mode.add_argument("--ksef-receipt", action="store_true", help="Archive one matched Polish FA(3) TEST receipt from local Core.")
    mode.add_argument("--hmrc-vat-receipt", action="store_true", help="Archive a matched UK sandbox VAT processing receipt.")
    mode.add_argument("--provider-events", choices=("by", "ir", "ls", "ws", "vu", "bg", "bj", "cd", "bo", "cg", "cy", "fr", "cz", "fi", "gr", "hu", "it", "jp", "kr", "my", "ne", "no", "pe", "ph", "pl", "pt", "ro", "rs", "rw", "tn", "se", "sk", "si", "ua"),
                      help="Archive dated milestones for an authorized record through local Core.")
    parser.add_argument("--reference", help="Local Core alias for the record.")
    parser.add_argument("--organization", help="Local organization alias.")
    parser.add_argument("--environment", choices=("test", "prod", "demo", "specimen"), help="Use specimen for a published Belarus SPT or Iranian invoice example.")
    parser.add_argument("--core-port", type=int, help="Local Core HTTP port (default: 8765).")
    parser.add_argument("--output", required=True, help="Archive path or - for stdout.")
    parser.add_argument("--limit", type=int, help="Number of messages for --read (default: 25).")
    args = parser.parse_args()
    country = args.madrid or args.mdex or args.vies or args.public_case or args.notify or args.provider_events
    if args.ksef_receipt or args.hmrc_vat_receipt:
        country = "pl" if args.ksef_receipt else "gb"
    if country:
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,31}", args.reference or ""):
            parser.error("A provider lookup requires a valid local --reference alias.")
        if not ORGANIZATION.fullmatch(args.organization or "") or not args.environment:
            parser.error("A provider lookup requires a local --organization alias and --environment.")
        if args.environment == "specimen" and args.provider_events not in ("by", "ir", "ls"):
            parser.error("Use specimen with a supported local receipt example.")
        if (args.public_case or args.madrid) and args.environment != "prod":
            parser.error("Public observations require --environment prod.")
        if args.ksef_receipt and args.environment != "test":
            parser.error("The KSeF receipt workflow requires --environment test.")
        if args.environment == "demo" and country not in ("kr", "ne") or country == "kr" and args.environment == "test":
            parser.error("Use demo for a Korean or Niger example. Korean authorized records use prod.")
        if args.provider_events and country not in ("by", "ir", "ls", "kr", "ne") and args.environment != ("prod" if country in ("fr", "ua") else "test"):
            parser.error("Use prod for France or Ukraine and test for the other provider event adapters.")
        if args.core_port is not None and not 1 <= args.core_port <= 65535:
            parser.error("--core-port must be between 1 and 65535.")
    elif args.za_monthly:
        if not ORGANIZATION.fullmatch(args.organization or "") or any(
                value is not None for value in (args.reference, args.environment, args.core_port)):
            parser.error("Use --organization with the monthly eTenders file.")
    elif any(value is not None for value in (args.reference, args.organization, args.environment, args.core_port)):
        parser.error("Provider options require a provider lookup mode.")
    if args.limit is not None and (not args.read or not 1 <= args.limit <= 100):
        parser.error("--limit must be between 1 and 100 and requires --read.")
    paths = [args.db.resolve(), *(Path(p).resolve() for p in (args.input, args.output) if p not in (None, "-"))]
    if args.za_monthly:
        paths.append(args.za_monthly.resolve())
        if any(path.is_relative_to(Path(__file__).resolve().parent) for path in paths):
            parser.error("Keep eTenders data and archives outside the Bell checkout.")
    if args.madrid and any(path.is_relative_to(Path(__file__).resolve().parent) for path in paths):
        parser.error("Keep the Madrid database and export outside the Bell checkout.")
    if args.mdex and any(path.is_relative_to(Path(__file__).resolve().parent) for path in paths):
        parser.error("Keep the MDEX database and export outside the Bell checkout.")
    if args.vies and any(path.is_relative_to(Path(__file__).resolve().parent) for path in paths):
        parser.error("Keep the VIES database and export outside the Bell checkout.")
    if len(set(paths)) != len(paths):
        parser.error("Database, source and export must have different paths.")
    try:
        if args.read:
            snapshot = read_archive(args.db, args.limit or 25)
            if snapshot.get("service") == madrid.SERVICE and any(path.is_relative_to(Path(__file__).resolve().parent) for path in paths):
                raise ValueError("Keep the Madrid database and export outside the Bell checkout.")
        else:
            if args.madrid:
                source = madrid.lookup(country, args.reference, args.organization, args.environment, args.core_port or 8765)
            elif args.za_monthly:
                source = etenders.monthly_snapshot(args.za_monthly, args.organization)
            elif args.vies:
                source = vies.lookup(country, args.reference, args.organization, args.environment, args.core_port or 8765)
            elif country:
                source = provider_snapshot(country, args.reference, args.organization, args.environment,
                                           args.core_port or 8765, vat_receipt=args.hmrc_vat_receipt,
                                           ksef_buyer=args.provider_events == "pl", by_import=args.provider_events == "by",
                                           mdex_receipt=bool(args.mdex))
            else:
                source = read_snapshot(args.input)
            added, snapshot = ingest(args.db, source)
        if args.output == "-":
            print(json.dumps(snapshot, ensure_ascii=True))
        else:
            export(Path(args.output), snapshot)
    except (OSError, OverflowError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"Bell: {error}\n")
    if not args.read:
        print(f"Bell: added {added}, total {len(snapshot['items'])}",
              file=sys.stderr if args.output == "-" else sys.stdout)


if __name__ == "__main__":
    main()
