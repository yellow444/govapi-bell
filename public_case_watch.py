"""Vocabulary shared by the local public-register reader and Bell's archive format."""

from base64 import urlsafe_b64decode, urlsafe_b64encode
from datetime import date, datetime
import json
import re


XPLAN_STAGES = {
    "סיום טיפול": "Processing completed",
    "ביטול פרסום": "Publication cancelled",
    "התכנית אושרה": "Plan approved",
    "הערות והשגות הציבור": "Public comments and objections",
    "קבלת תכנית": "Plan received",
    "לא מולאו תנאים": "Conditions unmet",
    "פרסום תיקון לפי 106 ב": "Publication of amendment under section 106(b)",
    "פרסום הכנה": "Preparation notice published",
    "פרסום אישור": "Approval notice published",
    "התכנית פורסמה": "Plan published",
    "הועברה לו. מקומית": "Transferred to local committee",
    "טיפול בבקשה": "Application being processed",
    "העברה להערות והשגות": "Referred for comments and objections",
    "בתהליך אישור": "Approval in progress",
    "בתהליך הפקדה": "Deposit in progress",
    "אושרה הקלה": "Variance approved",
    "פרסום תנאים": "Conditions published",
    "התכנית נדחתה": "Plan rejected",
    "קיום תנאי סף": "Threshold conditions met",
    "דחיית תכנית": "Rejection of plan",
    "תיקון תכנית": "Plan amendment",
    "תסקיר סביבתי": "Environmental impact assessment",
    "בתהליך פרסום": "Publication in progress",
    "פרסום הבקשה": "Application published",
    "החלטה בדיון": "Decision at hearing",
    "טרום הפקדה": "Before deposit",
    "פרסום הפקדה": "Deposit notice published",
    "רישום התנגדויות לפי 106ב'": "Registering objections under section 106(b)"
}


ZURICH_STATES = ("fixed - council", "external", "confirmed", "not contactable", "jurisdiction unk")
HELSINKI_SOURCE = "City of Helsinki · Helsinki feedback API · CC BY 4.0"
HELSINKI_URL = "https://hri.fi/data/en_GB/dataset/helsingin-kaupungin-palauterajapinta"
SRI_LANKA_RTI_ORDER = "RTI Commission order published"
HONDURAS_ACK = "Commission acknowledged merger notification"
UGANDA_APPEAL_STATES = {"published": "PPDA Appeals Tribunal decision published",
                        "struck out": "Application struck out in published Tribunal decision",
                        "dismissed": "Application dismissed in published Tribunal decision"}
KENYA_REVIEW_STATES = {"published": "Review Board decision published",
                       "struck out": "Review request struck out in published decision",
                       "dismissed": "Review request dismissed in published decision"}
MALDIVES_APPEALS = {"completed": "Decision document listed in Completed register",
                   "ongoing": "Appeal listed in Ongoing register",
                   "returned": "Appeal listed in Returned register"}


JOIN_SOURCE = "National Development Council · JOIN public policy proposals"
JOIN_URL = "https://join.gov.tw/idea/index"
JOIN_STATES = ("Endorsement threshold not reached", "Agency response published")


HUE_SOURCE = "City of Huế · Hue-S public field reports"
HUE_URL = "https://tuongtac.hue.gov.vn/"
HUE_STATES = ("Field report received", "Handling result published", "Field report not accepted")
BOTSWANA_APPROVAL = "Unconditional merger approval in saved CCA decision"
BOTSWANA_SOURCE = "Botswana Competition and Consumer Authority · operator-saved decision PDF"
BOTSWANA_URL = "https://www.competitionauthority.co.bw/index.php/merger-decisions"
REKABET_SOURCE = "Turkish Competition Authority · Competition Board decisions"
REKABET_URL = "https://www.rekabet.gov.tr/tr/Kararlar"
REKABET_APPROVAL = "Transaction authorized in Competition Board decision"
CCI_SOURCE = "Competition Commission of India · Section 31 orders"
CCI_URL = "https://www.cci.gov.in/combination/orders-section31"
CCI_APPROVAL = "Combination approval recorded in Section 31 order"
VC_SOURCE = "Financial Services Authority · domestic insurance licence register"
VC_URL = "https://fsasvg.com/licensed-insurance-and-pension-plans-2/"
VC_INSURANCE = {"general": "Listed for motor and general insurance for the published period",
                "long-term": "Listed for long-term insurance for the published period"}


def vc_period(year):
    if not isinstance(year, str) or not re.fullmatch(r"[1-9][0-9]{3}", year):
        raise ValueError("Expected the calendar year of the published FSA licence period.")
    return {"licence_period_start": f"{year}-01-01", "licence_period_end": f"{year}-12-31"}


LAOREG_LISTED = "Product registration listed in the FDD dashboard"
LAOREG_SOURCE = "Lao Food and Drug Department · LAOREG Registered Products Dashboard"
LAOREG_URL = "https://laoreg.online/dash/index.php"


def laoreg_dates(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}\.[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Expected the authorization and expiry dates printed by LAOREG.")
    issued, expires = (date.fromisoformat(part) for part in value.split("."))
    if expires < issued:
        raise ValueError("The LAOREG expiry precedes the authorization.")
    return {"authorization_date": issued.isoformat(), "expiry_date": expires.isoformat()}


ECAS_ISSUED = "ECAS certificate listed in the Ministry register"
ECAS_SOURCE = "UAE Ministry of Industry and Advanced Technology · Product Conformity Data"
ECAS_URL = "https://moiat.gov.ae/en/open-data/product-conformity-data"
ONSSA_APPROVAL = "Plant-food establishment approval listed in the selected ONSSA register"
ONSSA_SUSPENDED = "Plant-food establishment approval marked suspended in the selected ONSSA register"
ONSSA_SOURCE = "ONSSA · plant-food establishment approval register"
ONSSA_URL = "https://www.onssa.gov.ma/agerements-et-autorisations/"
BHUTAN_ACCEPTED = "Department accepted the selected supplier’s bid"
BHUTAN_SOURCE = "Bhutan Department of Surface Transport · Ministry-published e-GP letter of acceptance"
BHUTAN_URL = "https://www.moit.gov.bt/"
MACAO_AWARD = "Written consultation awarded to the selected company"
MACAO_SOURCE = "Macao Labour Affairs Bureau · written consultation award decision"
MACAO_URL = "https://www.dsal.gov.mo/pt/standard/concurso_publico_c.html"
KI_AWARD = "CPU published the award for the selected supplier"
KI_SOURCE = "Kiribati Central Procurement Unit · awarded contracts"
KI_URL = "https://procurement.gov.ki/-189"
GHANA_AWARD = "Contract award approved for the selected supplier"
GHANA_SOURCE = "Ghana Electronic Procurement System · contract award notice"
GHANA_URL = "https://www.ghaneps.gov.gh/epps/viewAllAwardedContracts.do"
CHINA_CLEARANCE = "Merger cleared without conditions in the SAMR weekly list"
CHINA_SOURCE = "SAMR · retained weekly list of unconditional clearances"
CHINA_URL = "https://www.samr.gov.cn/fldes/ajgs/wtjjz/index.html"
MONGOLIA_REACHED = "Petition reached its signature threshold"
MONGOLIA_SOURCE = "State Great Khural · D-Petition"
MONGOLIA_URL = "https://petition.parliament.mn/Index"
GREENBOOK_ACTIVE = "Drug registration marked Active in Greenbook"
GREENBOOK_SOURCE = "NAFDAC · Nigeria Greenbook registered products"
GREENBOOK_URL = "https://greenbook.nafdac.gov.ng/"
CROATIA_UPHELD = "Constitutional complaint upheld in the published decision"
CROATIA_SOURCE = "Narodne novine · Constitutional Court of the Republic of Croatia"
CROATIA_URL = "https://narodne-novine.nn.hr/"
BANGLADESH_AWARD = "Contract award published for the selected supplier"
BANGLADESH_SOURCE = "Bangladesh Public Procurement Authority · contract awards"
BANGLADESH_URL = "https://www.bppa.gov.bd/contract-award/contract-award-list.html"


def bppa_dates(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}\.\d{4}-\d{2}-\d{2}", value):
        raise ValueError("Expected the notification and signing dates of the BPPA award.")
    notified, signed = (date.fromisoformat(part) for part in value.split("."))
    if signed < notified:
        raise ValueError("The signing day precedes the notification in the BPPA award.")
    return {"notification_date": notified.isoformat(), "contract_signing_date": signed.isoformat()}


BAHRAIN_OPENED = "Financial Bid Opened"
BAHRAIN_SOURCE = "Bahrain Tender Board · retained eTendering opening report"
BAHRAIN_URL = "https://etendering.tenderboard.gov.bh/Tenders/publicDash"
COMPANY_REGISTERS = {
    "pg": ("Investment Promotion Authority · public entity search", "https://www.ipa.gov.pg/Corp/Search.aspx"),
    "sb": ("Company Haus · operator-saved public company search", "https://www.solomonbusinessregistry.gov.sb/companies/how-to-search-companies/"),
}
COMPANY_STATES = {
    "pg": ("Registered", "Struck-Off", "Removed", "Suspended", "Void", "In Liquidation", "Liquidated",
           "Not Yet Re-Registered", "In Receivership", "Amalgamated", "Registered - In Removal"),
    "sb": ("Registered", "Amalgamated", "Removed", "In Liquidation", "In Receivership"),
}
TONGA_CT_LISTED = "Company listed in the Revenue consumption tax register"
TONGA_CT_SOURCE = "Ministry of Revenue and Customs · CT Registration"

LIBERIA_AWARD = "PPCC lists an active award for the selected supplier"
LIBERIA_SOURCE = "Liberia Public Procurement and Concessions Commission · compiled release"
LIBERIA_URL = "https://eprocurement.ppcc.gov.lr/ocds/report/home.action#/records"


LIBERIA_ARCHIVE = "https://data.open-contracting.org/en/publication/156/download?name=2026.jsonl.gz"
LIBERIA_TENDER_SOURCE = "Liberia PPCC · compiled releases in the Open Contracting Partnership archive"
LIBERIA_TENDER_STATES = ("planned", "active", "cancelled", "unsuccessful", "complete", "withdrawn")
LIBERIA_UNPUBLISHED = "status not published"
LIBERIA_SUPPLIER = "PPCC supplier awards"
LIBERIA_BUYER_AWARDS = "PPCC buyer awards"
LIBERIA_DECISION = "PPCC award decision"
LIBERIA_BUYER = "PPCC buyer tenders"


def _liberia_value(value):
    if (not isinstance(value, dict) or set(value) != {"amount", "currency"}
            or type(value["amount"]) not in (int, float) or value["amount"] < 0
            or not isinstance(value["currency"], str) or not re.fullmatch("[A-Z]{3}", value["currency"])):
        raise ValueError("Invalid PPCC value.")


def _liberia_parties(parties):
    if not isinstance(parties, list):
        raise ValueError("Invalid PPCC parties.")
    ids = set()
    for party in parties:
        if (not isinstance(party, dict) or set(party) != {"id", "name"}
                or not isinstance(party["id"], str) or not re.fullmatch(r"[0-9]{1,20}", party["id"])
                or party["id"] in ids or not isinstance(party["name"], str)
                or not party["name"].strip() or len(party["name"]) > 512):
            raise ValueError("Invalid PPCC party.")
        ids.add(party["id"])
    return sorted(parties, key=lambda row: row["id"])


def _liberia_token(data):
    raw = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return urlsafe_b64encode(raw).decode().rstrip("=")


LIBERIA_PROCUREMENT_FIELDS = ("buyer", "procurement_method", "procurement_method_details",
                              "has_enquiries", "award_period")
LIBERIA_SCOPE_FIELDS = ("description", "main_procurement_category", "submission_method",
                        "eligibility_criteria", "items")
LIBERIA_BUDGET_FIELDS = ("project_id", "budget")


def _liberia_scope(terms):
    for field in ("description", "main_procurement_category", "eligibility_criteria"):
        value = terms[field]
        if value is not None and (not isinstance(value, str) or not value.strip()):
            raise ValueError("Invalid PPCC tender text.")
    methods = terms["submission_method"]
    if methods is not None and (not isinstance(methods, list) or
                                any(not isinstance(m, str) or not m.strip() for m in methods)):
        raise ValueError("Invalid PPCC submission method.")
    items = terms["items"]
    if items is None:
        return {"items": None, "submission_method": None if methods is None else sorted(methods)}
    if not isinstance(items, list):
        raise ValueError("Invalid PPCC items.")
    by_id = {}
    for item in items:
        if not isinstance(item, dict) or set(item) != {"id", "description", "classification"}:
            raise ValueError("Invalid PPCC item.")
        classification = item["classification"]
        if not isinstance(classification, dict) or set(classification) != {"id", "scheme", "description", "uri"}:
            raise ValueError("Invalid PPCC classification.")
        if any(not isinstance(v, str) or not v.strip() for v in (item["id"], item["description"], *classification.values())):
            raise ValueError("Invalid PPCC item text.")
        if item["id"] in by_id:
            raise ValueError("Duplicate PPCC item ID.")
        by_id[item["id"]] = item
    return {"items": [by_id[key] for key in sorted(by_id)],
            "submission_method": None if methods is None else sorted(methods)}


def liberia_terms_key(terms):
    base = {"value", "enquiry_period", "number_of_tenderers", "tenderers"}
    procurement = base.union(LIBERIA_PROCUREMENT_FIELDS)
    scope = procurement.union(LIBERIA_SCOPE_FIELDS)
    if not isinstance(terms, dict) or set(terms) not in (base, procurement, scope, scope.union(LIBERIA_BUDGET_FIELDS)):
        raise ValueError("Invalid PPCC tender terms.")
    if "budget" in terms:
        project = terms["project_id"]
        if project is not None and (not isinstance(project, str) or not project.strip()):
            raise ValueError("Invalid PPCC project ID.")
        if terms["budget"] is not None:
            _liberia_value(terms["budget"])
    extended = "items" in terms
    if extended:
        terms = {**terms, **_liberia_scope(terms)}
    if "buyer" in terms:
        if terms["buyer"] is not None:
            _liberia_parties([terms["buyer"]])
        for field in ("procurement_method", "procurement_method_details"):
            method = terms[field]
            if method is not None and (not isinstance(method, str) or not method.strip() or len(method) > 512):
                raise ValueError("Invalid PPCC procurement method.")
        if terms["has_enquiries"] is not None and type(terms["has_enquiries"]) is not bool:
            raise ValueError("Invalid PPCC enquiry flag.")
        award = terms["award_period"]
        if award is not None:
            if not isinstance(award, dict) or not award or not set(award) <= {"startDate", "endDate"}:
                raise ValueError("Invalid PPCC award period.")
            for stamp in award.values():
                liberia_award_times(stamp, stamp)
    if not extended or terms["value"] is not None:
        _liberia_value(terms["value"])
    period = terms["enquiry_period"]
    if not extended or period is not None:
        if not isinstance(period, dict) or set(period) != {"startDate", "endDate"}:
            raise ValueError("Invalid PPCC enquiry period.")
        liberia_award_times(period["startDate"], period["endDate"])
    count = terms["number_of_tenderers"]
    if type(count) is not int or count < 0:
        raise ValueError("Invalid PPCC tenderer count.")
    parties = terms["tenderers"]
    if parties is not None:
        parties = _liberia_parties(parties)
        if len(parties) != count:
            raise ValueError("PPCC tenderer count does not match the list.")
    return _liberia_token({**terms, "tenderers": parties})


def liberia_awards_key(awards):
    """Encode the tracked fields in stable award and supplier order."""
    return _liberia_token(_liberia_awards(awards))


def _liberia_awards(awards):
    if not isinstance(awards, list):
        raise ValueError("Invalid PPCC awards.")
    records = {}
    for award in awards:
        if not isinstance(award, dict) or set(award) != {"id", "status", "date", "suppliers", "value"}:
            raise ValueError("Invalid PPCC award.")
        key = award["id"]
        if not isinstance(key, str) or not re.fullmatch(r"[0-9]{1,20}", key) or key in records:
            raise ValueError("Invalid or duplicate PPCC award ID.")
        if award["status"] not in ("pending", "active", "cancelled", "unsuccessful"):
            raise ValueError("Invalid PPCC award status.")
        liberia_award_times(award["date"], award["date"])
        _liberia_value(award["value"])
        suppliers = award["suppliers"]
        if not suppliers:
            raise ValueError("Missing PPCC award suppliers.")
        records[key] = {**award, "suppliers": _liberia_parties(suppliers)}
    return [records[key] for key in sorted(records)]


def liberia_buyer_filters(query):
    match = re.fullmatch(r"buyer:([0-9]{1,20})(?:\?([^?]+))?", query)
    if not match:
        raise ValueError("Invalid PPCC buyer query.")
    filters = {"buyer_id": match[1]}
    for part in match[2].split("&") if match[2] else []:
        key, _, value = part.partition("=")
        if key in filters or key not in ("status", "category", "from", "to"):
            raise ValueError("Invalid or repeated PPCC filter.")
        if key == "status" and value not in LIBERIA_TENDER_STATES:
            raise ValueError("Invalid PPCC status.")
        if key == "category" and value not in ("goods", "services", "works"):
            raise ValueError("Invalid PPCC category.")
        if key in ("from", "to") and date.fromisoformat(value).isoformat() != value:
            raise ValueError("Expected YYYY-MM-DD.")
        filters[key] = value
    if filters.get("from", "") > filters.get("to", "9999-12-31"):
        raise ValueError("Invalid PPCC deadline range.")
    return filters


def liberia_deadline_matches(filters, deadline):
    if deadline is None:
        return "from" not in filters and "to" not in filters
    liberia_award_times(deadline, deadline)
    return filters.get("from", "") <= deadline[:10] <= filters.get("to", "9999-12-31")


def liberia_buyer_key(snapshot):
    if not isinstance(snapshot, dict) or set(snapshot) != {"query", "deadlines"}:
        raise ValueError("Invalid PPCC buyer snapshot.")
    filters = liberia_buyer_filters(snapshot["query"])
    deadlines = snapshot["deadlines"]
    if not isinstance(deadlines, dict):
        raise ValueError("Invalid PPCC deadlines.")
    for number, deadline in deadlines.items():
        if not re.fullmatch(r"[1-9][0-9]{0,19}", number) or not liberia_deadline_matches(filters, deadline):
            raise ValueError("Invalid PPCC tender or deadline.")
    token = _liberia_token(snapshot)
    if len(token) > 16000:
        raise ValueError("PPCC buyer snapshot too large.")
    return token


def liberia_buyer_observation(value):
    if not isinstance(value, str) or len(value) > 16000:
        raise ValueError("Invalid PPCC buyer observation.")
    return {"status": LIBERIA_BUYER, **_liberia_decode(value, liberia_buyer_key)}


def liberia_buyer_event(value):
    sequence, details = value.split(".", 1)
    if not re.fullmatch(r"[1-9][0-9]{0,8}", sequence):
        raise ValueError("Invalid PPCC buyer sequence.")
    return {"sequence": int(sequence), **liberia_buyer_observation(details)}


def liberia_supplier_key(history):
    return _liberia_history_key(history, "supplier_id")


def liberia_buyer_awards_key(history):
    return _liberia_history_key(history, "buyer_id")


def _liberia_history_key(history, field):
    if not isinstance(history, dict) or set(history) != {field, "awards"}:
        raise ValueError("Invalid PPCC award history.")
    party = history[field]
    if not isinstance(party, str) or not re.fullmatch(r"[0-9]{1,20}", party):
        raise ValueError("Invalid PPCC party ID.")
    groups = {}
    if not isinstance(history["awards"], list):
        raise ValueError("Invalid PPCC awards.")
    for row in history["awards"]:
        if not isinstance(row, dict):
            raise ValueError("Invalid PPCC award.")
        tender = row.get("tender_id")
        if not isinstance(tender, str) or not re.fullmatch(r"[1-9][0-9]{0,19}", tender):
            raise ValueError("Invalid PPCC tender ID.")
        groups.setdefault(tender, []).append({k: v for k, v in row.items() if k != "tender_id"})
    awards = []
    seen = set()
    for tender in sorted(groups):
        for award in _liberia_awards(groups[tender]):
            if field == "supplier_id" and not any(row["id"] == party for row in award["suppliers"]):
                raise ValueError("PPCC supplier is absent from the award.")
            if field == "buyer_id" and award["id"] in seen:
                raise ValueError("Ambiguous PPCC award ID.")
            seen.add(award["id"])
            awards.append({"tender_id": tender, **award})
    return _liberia_token({field: party, "awards": awards})


def liberia_buyer_awards_observation(value):
    if not isinstance(value, str) or len(value) > 16000:
        raise ValueError("Invalid PPCC buyer awards observation.")
    return {"status": LIBERIA_BUYER_AWARDS, **_liberia_decode(value, liberia_buyer_awards_key)}


def liberia_buyer_awards_event(value):
    sequence, details = value.split(".", 1)
    if not re.fullmatch(r"[1-9][0-9]{0,8}", sequence):
        raise ValueError("Invalid PPCC buyer awards sequence.")
    return {"sequence": int(sequence), **liberia_buyer_awards_observation(details)}


def liberia_supplier_observation(value):
    if not isinstance(value, str) or len(value) > 16000:
        raise ValueError("Invalid PPCC supplier observation.")
    return {"status": LIBERIA_SUPPLIER, **_liberia_decode(value, liberia_supplier_key)}


def liberia_supplier_event(value):
    sequence, details = value.split(".", 1)
    if not re.fullmatch(r"[1-9][0-9]{0,8}", sequence):
        raise ValueError("Invalid PPCC supplier sequence.")
    return {"sequence": int(sequence), **liberia_supplier_observation(details)}


def liberia_decision_key(decision):
    if not isinstance(decision, dict) or set(decision) != {"tender_id", "award_id", "value", "status", "description"}:
        raise ValueError("Invalid PPCC decision.")
    if not re.fullmatch(r"[1-9][0-9]{0,19}", decision["tender_id"]) or not re.fullmatch(r"[0-9]{1,20}", decision["award_id"]):
        raise ValueError("Invalid PPCC decision identifiers.")
    if decision["status"] not in ("pending", "active", "cancelled", "unsuccessful"):
        raise ValueError("Invalid PPCC award status.")
    _liberia_value(decision["value"])
    description = decision["description"]
    if description is not None and (not isinstance(description, str) or
                                    any(not c.isprintable() and c not in "\r\n\t" for c in description)):
        raise ValueError("Invalid PPCC description.")
    token = _liberia_token(decision)
    if len(token) > 16000:
        raise ValueError("PPCC decision too large.")
    return token


def liberia_decision_observation(value):
    if not isinstance(value, str) or len(value) > 16000:
        raise ValueError("Invalid PPCC decision observation.")
    return _liberia_decode(value, liberia_decision_key)


def liberia_decision_event(value):
    sequence, details = value.split(".", 1)
    if not re.fullmatch(r"[1-9][0-9]{0,8}", sequence):
        raise ValueError("Invalid PPCC decision sequence.")
    return {"sequence": int(sequence), **liberia_decision_observation(details)}


def _liberia_decode(token, encode):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", token):
        raise ValueError("Invalid PPCC token.")
    data = json.loads(urlsafe_b64decode(token + "=" * (-len(token) % 4)).decode())
    if encode(data) != token:
        raise ValueError("Invalid PPCC snapshot.")
    return data


def liberia_tender_observation(value):
    if not isinstance(value, str) or len(value) > 16000:
        raise ValueError("Invalid PPCC tender observation.")
    fields = value.split("|")
    if len(fields) not in (5, 6, 7):
        raise ValueError("Invalid PPCC tender fields.")
    number, status, deadline, amendments, documents = fields[:5]
    awards = _liberia_decode(fields[5], liberia_awards_key) if len(fields) >= 6 else None
    terms = dict.fromkeys(("value", "enquiry_period", "number_of_tenderers", "tenderers"))
    if len(fields) == 7:
        terms = _liberia_decode(fields[6], liberia_terms_key)
    if "budget" in terms:
        budget, estimate = terms["budget"], terms["value"]
        matches = None
        if budget is not None and estimate is not None and budget["currency"] == estimate["currency"]:
            matches = budget["amount"] == estimate["amount"]
        terms["budget_matches_value"] = matches
    states = LIBERIA_TENDER_STATES + (LIBERIA_UNPUBLISHED,) if "items" in terms else LIBERIA_TENDER_STATES
    if not re.fullmatch(r"[1-9][0-9]{0,19}", number) or status not in states:
        raise ValueError("Invalid PPCC tender identity or status.")
    end = deadline.replace("_", ":") or None
    if end is not None or "items" not in terms:
        liberia_award_times(end, end)
    changes = {}
    for entry in amendments.split(",") if amendments else []:
        key, stamp = entry.split("@")
        if not re.fullmatch(number + r" - [0-9]{1,20}", key) or key in changes:
            raise ValueError("Invalid PPCC amendment.")
        stamp = stamp.replace("_", ":")
        liberia_award_times(stamp, stamp)
        changes[key] = stamp
    files = {}
    for entry in documents.split(",") if documents else []:
        key, digest = entry.split("@")
        if not re.fullmatch(r"[0-9]{1,20}", key) or key in files or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("Invalid PPCC document.")
        files[key] = digest
    if list(changes) != sorted(changes) or list(files) != sorted(files):
        raise ValueError("Expected ordered PPCC entries.")
    return {"tender_id": number, "status": status, "deadline": end, "amendments": changes,
            "documents": files, "awards": awards, **terms}


def liberia_tender_event(value):
    sequence, details = value.split(".", 1)
    if not re.fullmatch(r"[1-9][0-9]{0,8}", sequence):
        raise ValueError("Invalid PPCC observation sequence.")
    return {"sequence": int(sequence), **liberia_tender_observation(details)}


def liberia_award_times(award, publication):
    for value in (award, publication):
        if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value):
            raise ValueError("Expected the UTC award and publication timestamps from the PPCC release.")
        datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    return {"award_at": award, "package_published_at": publication}


def liberia_observation_key(award, publication):
    liberia_award_times(award, publication)
    return (award + "." + publication).replace(":", "_")


def liberia_observation_times(key):
    parts = key.replace("_", ":").split(".")
    if len(parts) != 2:
        raise ValueError("Expected one PPCC award and one package publication timestamp.")
    return liberia_award_times(*parts)


LC_EDITION = "2025-07-31"
LC_SOURCE = "Saint Lucia Financial Services Regulatory Authority · registered insurers, July 2025"
LC_URL = "https://fsrastlucia.org/index.php/insurance-pensions/insurance-companies/regulated-entities"
LC_MANAGED = "Insurer listed under judicial management"
LC_CLASSES = {"general": "General", "life-accident": "Long-term & Personal Accident",
              "life-industrial-accident": "Long-term, Industrial Life & Personal Accident"}


def lc_observation(business):
    if not isinstance(business, str) or business not in LC_CLASSES:
        raise ValueError("Expected a class printed in the FSRA register.")
    return {"status": LC_MANAGED, "class_of_business": LC_CLASSES[business], "register_as_of": LC_EDITION}


LS_ACK = "Verified the signed Lekuka receipt acknowledgement"
LS_SPECIMEN = "Verified a signed specimen receipt acknowledgement"
LS_SOURCE = "Revenue Services Lesotho · Lekuka receipt verification"
LS_URL = "https://www.rsl.org.ls/lekuka/documents"
IR_SUCCESS = "Tax administration processed the invoice successfully"
IR_FAILED = "Tax administration rejected the invoice during processing"
IR_SOURCE = "Iranian National Tax Administration · invoice processing inquiry"
IR_LIFECYCLE_SOURCE = "Iranian National Tax Administration · invoice lifecycle inquiry"
IR_LIFECYCLE_URL = "https://tp.tax.gov.ir/requestsmanager/api/v2/inquiry-invoice-status"
IR_LIFECYCLE = {
    "APPROVED": "Invoice lifecycle · approved",
    "REJECTED": "Invoice lifecycle · rejected",
    "SYSTEMIC_APPROVED": "Invoice lifecycle · approved by the system",
    "SYSTEMIC_REJECTED": "Invoice lifecycle · rejected by the system",
    "AWAITING_REACTION": "Invoice lifecycle · awaiting a reaction",
    "NO_NEED_REACTION": "Invoice lifecycle · no reaction required",
    "IMPOSSIBLE_REACTION": "Invoice lifecycle · reaction unavailable",
    "CANCELED": "Invoice lifecycle · canceled",
    "DELETED": "Invoice lifecycle · deleted",
}
IR_URL = "https://tp.tax.gov.ir/requestsmanager/api/v2/"

KH_SAMPLE = "Verify marked the CDC sample QIP certificate valid"
KH_ISSUED = "Verify marked the CDC QIP certificate valid"
KH_SOURCE = "Council for the Development of Cambodia · Verify.gov.kh"
KH_URL = "https://verify.gov.kh/verify"

GM_LISTED = "Clearing agent listed in the GRA directory"
GM_SOURCE = "Gambia Revenue Authority · Find Clearing Agents"
GM_URL = "https://asycuda.gra.gm/asyworld/public/services"


KW_EMONEY = ("Large e-Money Service Provider", "Small e-Money Service Provider")
KW_SOURCE = "Central Bank of Kuwait · e-Money Services Providers register"
KW_URL = "https://www.cbk.gov.kw/en/supervision/regulated-entities/e-payment-of-funds-companies/emoney-services-providers"


LI_TRUST = {"restricted": "Trust company licence granted with restrictions",
            "full": "Trust company licence granted in full",
            "returned": "Trust company licence returned"}
LI_SOURCE = "Financial Market Authority Liechtenstein · quarterly changes to financial intermediaries"
LI_URL = "https://fma-li.li/de/standort/finanzmarktteilnehmer"


def li_trust_observation(value):
    if not isinstance(value, str):
        raise ValueError("Expected a trust company licence observation.")
    state, day, edition = value.split(".")
    if state not in LI_TRUST or not all(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", d) for d in (day, edition)):
        raise ValueError("Expected an FMA outcome, change date and quarter end.")
    changed, report = date.fromisoformat(day), date.fromisoformat(edition)
    if (report.month, report.day) not in ((3, 31), (6, 30), (9, 30), (12, 31)) or not report.replace(month=report.month-2, day=1) <= changed <= report:
        raise ValueError("The licence change falls outside the selected FMA quarter.")
    return {"status": LI_TRUST[state], "licence_change_date": day, "report_as_of": edition}


KG_AWARD = "Active award linked to the selected supplier's bid in the historical register"
KG_SOURCE = "Kyrgyz Ministry of Finance · Public Procurement Department · OCP 2022 archive"
KG_URL = "https://data.open-contracting.org/en/publication/29"


def kg_award_dates(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}\.[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Expected the historical award and compiled release dates.")
    award, compiled = (date.fromisoformat(day) for day in value.split("."))
    # Different UTC offsets can put an earlier instant up to two calendar dates ahead.
    # The reader checks instant order in the original timestamps.
    if not date(2022, 1, 1) <= compiled <= date(2022, 9, 30) or (award - compiled).days > 2:
        raise ValueError("Dates exceed the selected Kyrgyz archive edition.")
    return {"award_date": award.isoformat(), "compiled_release_date": compiled.isoformat()}


SC_STATE = "Securities dealer licence surrender published"
SC_SOURCE = "Seychelles Financial Services Authority · regulatory updates"
SC_URL = "https://fsaseychelles.sc/media-corner/regulatory-updates"


def sc_observation(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}\.[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Expected the surrender effective date and the FSA publication date.")
    effective, published = (date.fromisoformat(day).isoformat() for day in value.split("."))
    return {"status": SC_STATE, "surrender_effective_on": effective, "notice_published_on": published}


AZ_STATES = {"issued": "Payment institution licence issued", "revoked": "Payment institution licence revoked"}
AZ_SOURCE = "Central Bank of Azerbaijan · payment institutions register"
AZ_URL = "https://www.cbar.az/page-854/payment-institutions?language=en"


def az_observation(value):
    if not isinstance(value, str) or not re.fullmatch(r"(?:issued|revoked)\.[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Expected the selected payment licence event and Central Bank date.")
    event, day = value.split(".")
    field = "licence_issue_date" if event == "issued" else "licence_revocation_date"
    return {"status": AZ_STATES[event], field: date.fromisoformat(day).isoformat()}


MH_ACTIVE = "Corporation listed as Active in the RMI non-resident entity report"
MH_SOURCE = "Republic of the Marshall Islands Corporate Registry · Non-Resident Entity Report"
MH_URL = "https://resources.register-iri.com/CorpEntity/Corporate/Search"


def mh_report_key(existence, as_of):
    if (not isinstance(existence, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", existence)
            or not isinstance(as_of, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", as_of)):
        raise ValueError("Expected the RMI existence date and the report time in UTC.")
    if date.fromisoformat(existence) > datetime.strptime(as_of, "%Y-%m-%dT%H:%M:%SZ").date():
        raise ValueError("The existence date is later than the registry report.")
    return existence + "." + as_of.replace(":", "_")


def mh_observation(key):
    existence, _, stamp = key.partition(".")
    as_of = stamp.replace("_", ":")
    if key != mh_report_key(existence, as_of):
        raise ValueError("Expected the dated RMI registry report.")
    return {"status": MH_ACTIVE, "existence_date": existence, "report_as_of": as_of}


SN_OUTCOME = "CRD declared the procurement appeal inadmissible"
BF_APPROVED = "DGI approved the selected billing software version"
BF_SOURCE = "Burkina Faso DGI · billing software homologation"
BF_URL = "https://dgi.bf/verification/verification-logiciels-homologues"


def bf_observation(day):
    if not isinstance(day, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day):
        raise ValueError("Expected the DGI software approval date.")
    return {"status": BF_APPROVED, "approval_date": date.fromisoformat(day).isoformat()}


ET_SOURCE = "Ethiopian Ministry of Revenues · receipt-book orders"
ET_URL = "https://www.mor.gov.et/qr"
ET_STATES = {"Printed": "Receipt-book order marked Printed", "Not Printed": "Receipt-book order marked Not Printed"}


GD_SOURCE = "Grenada Authority for the Regulation of Financial Institutions · public notices"
GD_URL = "https://www.garfin.gd/index.php/publications/warnings"
GD_STATES = {"expired": "GARFIN reported the broker registration expired without renewal",
             "cancelled": "GARFIN reported cancellation of the broker registration at its request"}


def gd_observation(value):
    if not isinstance(value, str) or not re.fullmatch(r"(expired|cancelled)\.[0-9]{4}-[0-9]{2}-[0-9]{2}\.[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Expected the GARFIN disposition, registration event date and signed notice date.")
    basis, event, notice = value.split(".")
    if date.fromisoformat(event) > date.fromisoformat(notice):
        raise ValueError("The registration event follows the signed notice date.")
    field = "registration_expired_on" if basis == "expired" else "cancellation_effective_on"
    return {"status": GD_STATES[basis], field: event, "notice_dated_on": notice}


LB_SOURCE = "Lebanese Public Procurement Authority"
LB_URL = "https://www.ppa.gov.lb/en/contracts"
LB_STATES = {"award": "Lot award published", "signed": "Contract signed"}


def lb_observation(value):
    if not isinstance(value, str) or not re.fullmatch(r"(award|signed)\.[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Expected a PPA publication stage and date.")
    stage, day = value.split(".")
    return {"status": LB_STATES[stage], "date": date.fromisoformat(day).isoformat()}


AD_SOURCE = "Andorra Ombudsman · published complaint outcomes"
AD_URL = "https://www.raonadordelciutada.ad/es/documentos/"
AD_STATES = {"pending": "Complaint under examination",
             "complainant": "Resolution in favour of the complainant",
             "administration": "Resolution in favour of the administration"}


def ad_observation(value):
    if not isinstance(value, str) or not re.fullmatch(r"(2022|2023)\.(pending|complainant|administration)", value):
        raise ValueError("Expected the Ombudsman report year and a supported complaint outcome.")
    year, code = value.split(".")
    return {"report_year": int(year), "status": AD_STATES[code]}


SN_SOURCE = "Senegal ARCOP · CRD procurement appeal decisions"
SN_URL = "https://arcop.sn/category/decisions-crd/"


def sn_observation(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}\.[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Expected the CRD filing receipt date and decision date.")
    filing, decision = value.split(".")
    if date.fromisoformat(filing) > date.fromisoformat(decision):
        raise ValueError("The CRD decision predates the appeal's filing receipt.")
    return {"status": SN_OUTCOME, "filing_received_on": filing, "decision_date": decision}


BY_ACTIVE = "MNS lists the organization as an active taxpayer"
BY_SOURCE = "Belarus MNS · State Register of Taxpayers"
BY_URL = "https://grp.nalog.gov.by/grp/rest-api"


BY_SPT_ACK = "MNS portal acknowledged the import declaration"
BY_SPT_SOURCE = "Belarus MNS · SPT import acknowledgement"
BY_SPT_URL = "https://nalog.gov.by/landing-traceability/"
BY_SPT_ENVIRONMENTS = ("specimen", "test", "prod")


def by_receipt_time(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{14}", value):
        raise ValueError("Expected the local receipt time from the SPT acknowledgement.")
    stamp = datetime.strptime(value, "%Y%m%d%H%M%S")
    return {"status": BY_SPT_ACK, "receipt_time_local": stamp.isoformat(sep=" ")}


def by_registration(day):
    if not isinstance(day, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day):
        raise ValueError("Expected the GRP registration date.")
    date.fromisoformat(day)
    return {"status": BY_ACTIVE, "registration_date": day}


TL_GRANT = "BCTL announced a definitive Level C bank licence grant"
TL_SOURCE = "Banco Central de Timor-Leste · Governing Board press releases"
TL_URL = "https://www.bancocentral.tl/news/bctl/"


def tl_publication(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Select the printed publication date of the BCTL licence announcement.")
    date.fromisoformat(value)
    return {"status": TL_GRANT, "notice_published_on": value}


SZ_NOTICE = "ENPF named the selected supplier as best evaluated tenderer in its intention notice"
SZ_SOURCE = "Eswatini National Provident Fund · ESPPRA intention-to-award notices"
SZ_URL = "https://esppra.co.sz/award_intention.php"


def sz_publication(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Expected the printed first publication date of the notice.")
    date.fromisoformat(value)
    return {"status": SZ_NOTICE, "notice_published_on": value}


UZ_REISSUE = {"reorganization": "Crypto-exchange licence reissued following reorganization",
              "address": "Crypto-exchange licence reissued following a change of address"}
UZ_SOURCE = "NAPP Uzbekistan · crypto-asset service provider licence register"
UZ_URL = "https://napp.uz/en/pages/erlsp"


def uz_observation(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z]+\.[0-9]{4}-[0-9]{2}-[0-9]{2}\.[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Expected a NAPP reissue reason, order date and licence issue date.")
    reason, ordered, issued = value.split(".")
    if reason not in UZ_REISSUE or date.fromisoformat(ordered) > date.fromisoformat(issued):
        raise ValueError("The reissue reason or licence dates do not match the NAPP record.")
    return {"status": UZ_REISSUE[reason], "order_date": ordered, "licence_issue_date": issued}


BS_EDITION = "2026-10-23"
BS_SOURCE = "Central Bank of The Bahamas · operator-saved supervised institutions register"
BS_URL = "https://www.centralbankbahamas.com/bank-supervision/supervised-financial-institutions/supervised-financial-institutions-list-as-at-23-october-2026"
BS_STATES = {"credit-union": "Credit union listed in the supervised institutions register",
             "credit-union-in-liquidation": "Credit union marked In Liquidation in the supervised institutions register",
             "electronic-money": "Electronic money service provider listed in the supervised institutions register"}


def bs_observation(value):
    kind, separator, edition = value.partition(".")
    if not separator or kind not in BS_STATES or edition != BS_EDITION:
        raise ValueError("Unknown Central Bank register edition or supervision entry.")
    return {"status": BS_STATES[kind], "register_as_of": edition}


KOSOVO_AWARD = "Supplier listed on the archived award record"
KOSOVO_SOURCE = "Kosovo PPRC · annual archive from the Open Contracting Partnership"
KOSOVO_URL = "https://data.open-contracting.org/en/publication/115"
US_SOURCE = "City of Chicago · 311 Service Requests"
US_URL = "https://data.cityofchicago.org/Service-Requests/311-Service-Requests/v6vf-nfxy"
SL_SIGNED = "Signed contract published"
SL_SOURCE = "National Public Procurement Authority · signed contracts"
SL_URL = "https://nppa.gov.sl/contract-awards/"


def sl_signed_on(value, edition=None):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Select the date printed in the signed-contract table.")
    signed = date.fromisoformat(value)
    actual = "2021" if signed.year == 2021 else "2022-q1" if signed.year == 2022 and signed.month <= 3 else None
    if actual is None or edition is not None and actual != edition:
        raise ValueError("The signature date is outside the selected NPPA edition.")
    return value


WIPO_CASES = {
    "fm": ("Micronesia", ("transfer", "terminated")),
    "pw": ("Palau", ("transfer", "terminated")),
    "qa": ("Qatar", ("transfer", "terminated")),
    "so": ("Somalia", ("denied", "terminated")),
    "tj": ("Tajikistan", ("transfer",)),
    "tm": ("Turkmenistan", ("transfer", "terminated")),
    "tv": ("Tuvalu", ("transfer", "terminated")),
    "ve": ("Venezuela", ("transfer", "terminated")),
}
WIPO_URL = "https://www.wipo.int/en/web/amc/domain-name-disputes/search/index"
WIPO_LABELS = {"transfer": "Transfer ordered", "terminated": "Proceeding terminated", "denied": "Complaint denied"}
WIPO_SOURCES = {cc: (f"WIPO Arbitration and Mediation Center · {name} domain name cases", WIPO_URL)
                for cc, (name, _) in WIPO_CASES.items()}
QA_SOURCE, QA_URL = WIPO_SOURCES["qa"]
QA_STATES = {state: WIPO_LABELS[state] for state in WIPO_CASES["qa"][1]}


def wipo_observation(country, value):
    code, separator, stamp = value.partition(".")
    if code not in WIPO_CASES[country][1]:
        raise ValueError("This outcome is unavailable for the selected WIPO jurisdiction.")
    if code == "terminated":
        if separator:
            raise ValueError("The published termination summary has no decision date.")
        return {"status": WIPO_LABELS[code]}
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", stamp):
        raise ValueError("Use the date printed on the WIPO decision.")
    return {"status": WIPO_LABELS[code], "decision_date": date.fromisoformat(stamp).isoformat()}


def qa_observation(value):
    return wipo_observation("qa", value)


CM_SOURCE = "Cameroon · ARMP"
CM_URL = "https://www.armp.cm/recherche_avancee"
CM_STAGES = ("Invitation published", "Award published", "Multiple decisions published")


def cm_observation(value):
    if not isinstance(value, str):
        raise ValueError("Invalid ARMP observation.")
    invitation, *decisions = value.split("|")
    if not re.fullmatch(r"[1-9][0-9]{0,11}", invitation) or len(decisions) > 9:
        raise ValueError("Invalid ARMP publication set.")
    results = []
    previous = 0
    for decision in decisions:
        number, published, supplier, amount = decision.split("~")
        if (not re.fullmatch(r"[1-9][0-9]{0,11}", number) or int(number) <= previous
                or date.fromisoformat(published).isoformat() != published
                or not re.fullmatch(r"[^:|~\x00-\x1f]{1,200}", supplier)
                or supplier != " ".join(supplier.split()) or supplier.lower() in ("null", "none", "-")
                or not re.fullmatch(r"[1-9][0-9]{0,17}", amount)):
            raise ValueError("Invalid ARMP award.")
        previous = int(number)
        results.append({"id": number, "published_on": published, "supplier": supplier, "amount_fcfa": amount})
    return {"status": CM_STAGES[min(len(results), 2)], "invitation_id": invitation, "decisions": results}


def cm_event(value):
    sequence, details = value.split(".", 1)
    if not re.fullmatch(r"[1-9][0-9]{0,8}", sequence):
        raise ValueError("Invalid ARMP observation number.")
    return {"sequence": int(sequence), **cm_observation(details)}


def cm_changes(previous, current):
    if previous["invitation_id"] != current["invitation_id"]:
        raise ValueError("The ARMP invitation changed.")
    old = {item["id"]: item for item in previous["decisions"]}
    new = {item["id"]: item for item in current["decisions"]}
    if not old.keys() <= new.keys():
        raise ValueError("Incomplete ARMP decision history.")
    changes = {}
    for number, item in new.items():
        if number not in old:
            changes[number] = {"new_decision": item}
        else:
            fields = {key: {"old": old[number][key], "new": value}
                      for key, value in item.items() if old[number][key] != value}
            if fields:
                changes[number] = fields
    return changes


SS_SOURCE = "South Sudan · PPDAA"
SS_URL = "https://tenderportal.ppdaa.gov.ss/awarded-contracts"
SS_PROVIDERS = "https://tenderportal.ppdaa.gov.ss/active-providers"
SS_SUSPENDED = "https://tenderportal.ppdaa.gov.ss/suspended-providers"
SS_REGISTRATION = r"(?:PPDAA/)?[A-Z0-9]+-[0-9]{1,12}(?: / [A-Z0-9]+)?"


def ss_bid_observation(value):
    _, stage, listed, card, digest, *extra = value.split("|")
    procurement_type = procurement_method = procuring_entity = None
    if len(extra) in (4, 5) and extra[-4] == "details":
        procurement_type, procurement_method, procuring_entity = extra[-3:]
        if any(not field or len(field) > 250 or ":" in field or "\ufffd" in field
               or not field.isprintable() or field != " ".join(field.split()) for field in extra[-3:]):
            raise ValueError("Invalid PPDAA procurement details.")
        extra = extra[:-4]
    if extra and (len(extra) != 1 or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{4}", extra[0])):
        raise ValueError("Invalid PPDAA PDF deadline.")
    if (stage not in ("Current", "Closed")
            or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{4}", listed)
            or date.fromisoformat(card).isoformat() != card
            or not re.fullmatch(r"[0-9a-f]{64}", digest)):
        raise ValueError("Invalid PPDAA bid details.")
    deadline = datetime.strptime(listed, "%Y-%m-%dT%H%M")
    pdf = datetime.strptime(extra[0], "%Y-%m-%dT%H%M") if extra else None
    return {"status": stage, "list_deadline": deadline.isoformat(timespec="minutes"),
            "card_deadline": card, "dates_match": deadline.date().isoformat() == card,
            "pdf_deadline": pdf.isoformat(timespec="minutes") if pdf else None,
            "pdf_matches_list": pdf == deadline if pdf else None,
            "pdf_matches_card": pdf.date().isoformat() == card if pdf else None,
            "pdf_sha256": digest, "procurement_type": procurement_type,
            "procurement_method": procurement_method, "procuring_entity": procuring_entity}


def ss_observation(value):
    if not isinstance(value, str):
        raise ValueError("Invalid PPDAA observation.")
    if value.startswith("bid|"):
        return ss_bid_observation(value)
    if value.startswith("registration|"):
        _, number, status, name, category, ceiling, valid_until = value.split("|")
        if (len(number) > 64 or not re.fullmatch(SS_REGISTRATION, number)
                or status not in ("Active", "Suspended", "Unlisted")
                or (status == "Unlisted") != (not name)
                or (status == "Unlisted" and any((category, ceiling, valid_until)))
                or any(len(field) > 250 or ":" in field or field != " ".join(field.split())
                       or not field.isprintable() for field in (name, category, ceiling))
                or (valid_until and date.fromisoformat(valid_until).isoformat() != valid_until)):
            raise ValueError("Invalid PPDAA registration.")
        return {"registration_number": number, "status": status, "name": name or None,
                "category": category or None, "eligibility_ceiling": ceiling or None,
                "valid_until": valid_until or None}
    status, amount, currency, provider, awarded, signed = value.split("|")
    if (not re.fullmatch(r"[A-Za-z][A-Za-z -]{0,59}", status)
            or not re.fullmatch(r"(?:0|[1-9][0-9]{0,17})\.[0-9]{2}", amount)
            or not re.fullmatch(r"[A-Z]{3}", currency)
            or not re.fullmatch(r"[^:|\x00-\x1f]{1,200}", provider)
            or any(field != " ".join(field.split()) or field.lower() in ("null", "none", "n/a", "-")
                   for field in (status, provider))
            or any(date.fromisoformat(day).isoformat() != day for day in (awarded, signed))):
        raise ValueError("Invalid PPDAA contract details.")
    return {"status": status, "amount": amount, "currency": currency, "provider": provider,
            "award_date": awarded, "signing_date": signed}


def ss_event(value):
    sequence, details = value.split(".", 1)
    if not re.fullmatch(r"[1-9][0-9]{0,8}", sequence):
        raise ValueError("Invalid PPDAA observation number.")
    return {"sequence": int(sequence), **ss_observation(details)}


CNMP_URL = "https://marchespublics.gouv.dj/attribution"
CNMP_STATE = "CNMP procurement result"


def cnmp_snapshot(number, page, status, lots):
    if (not re.fullmatch(r"[0-9]{5}", number) or not re.fullmatch(r"cnmp-[a-z0-9]{1,32}", page)
            or not isinstance(status, str) or not 1 <= len(status) <= 80 or status != " ".join(status.split())
            or not status.isprintable() or not isinstance(lots, list) or not 1 <= len(lots) <= 64):
        raise ValueError("Invalid CNMP procurement.")
    seen = set()
    for row in lots:
        if not isinstance(row, dict) or set(row) != {"lot", "supplier", "amount", "currency", "award_date"}:
            raise ValueError("Invalid CNMP award.")
        lot, name, amount, stamp = row["lot"], row["supplier"], row["amount"], row["award_date"]
        if (lot in seen or (lot is None and len(lots) != 1)
                or (lot is not None and (type(lot) is not int or not 1 <= lot <= 999999))
                or not isinstance(name, str) or not 1 <= len(name) <= 200 or not name.isprintable()
                or name != " ".join(name.split()) or type(amount) is not int or not 1 <= amount <= 10**15
                or row["currency"] != "DJF" or not isinstance(stamp, str) or date.fromisoformat(stamp).isoformat() != stamp):
            raise ValueError("Invalid or duplicate CNMP lot.")
        seen.add(lot)
    data = [number, page, status, sorted(lots, key=lambda row: row["lot"] or 0)]
    raw = json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    return urlsafe_b64encode(raw).decode().rstrip("=")


def cnmp_event(value):
    match = re.fullmatch(r"([1-9][0-9]{0,9})\.([A-Za-z0-9_-]{1,65536})", value)
    if not match:
        raise ValueError("Invalid CNMP event.")
    token = match[2]
    try:
        data = json.loads(urlsafe_b64decode(token + "=" * (-len(token) % 4)))
        if not isinstance(data, list) or len(data) != 4 or cnmp_snapshot(*data) != token:
            raise ValueError("Noncanonical CNMP snapshot.")
    except (ValueError, TypeError, RecursionError):
        raise ValueError("Invalid CNMP snapshot.") from None
    number, page, status, lots = data
    return {"sequence": int(match[1]), "status": status, "number": number, "page": page, "lots": lots}


def check_cnmp_identity(previous, current):
    if ((previous["number"], previous["page"]) != (current["number"], current["page"])
            or [row["lot"] for row in previous["lots"]] != [row["lot"] for row in current["lots"]]):
        raise ValueError("The CNMP page or lot identities changed. Review the procurement before continuing.")


BA_STATES = {"award": "Award notice published", "termination": "Termination notice published",
             "contract": "Lot contract recorded", "procedure": "Procedure published",
             "lots": "Procedure lots published"}
BA_SOURCE = "Bosnia and Herzegovina · Public Procurement Agency"
BA_URL = "https://open.ejn.gov.ba/docs/index.html"


def ba_timestamp(value):
    match = re.fullmatch(r"([0-9]{8}T[0-9]{6})([0-9]{7})Z", value)
    if not match:
        raise ValueError("Invalid e-Nabavke timestamp.")
    stamp = datetime.strptime(match[1], "%Y%m%dT%H%M%S")
    return stamp.isoformat() + "." + match[2] + "Z"


def ba_procedure(value):
    _, record, stage, updated, notice, deadline, opening, *fields = value.split(".")
    if (stage not in ("Draft", "Announced", "PostAnnounced", "Completed")
            or not re.fullmatch(r"[1-9][0-9]{0,9}", notice) or len(fields) % 5 or len(fields) > 1000):
        raise ValueError("Invalid e-Nabavke procedure.")
    outcomes = []
    previous = None
    for offset in range(0, len(fields), 5):
        kind, identifier, number, announced, modified = fields[offset:offset + 5]
        if kind not in ("award", "termination"):
            raise ValueError("Invalid e-Nabavke outcome.")
        outcome = ba_observation(".".join((kind, identifier, announced, modified, number, record)))
        key = (kind, int(identifier))
        if previous is not None and key <= previous:
            raise ValueError("Duplicate or unordered e-Nabavke outcome.")
        previous = key
        outcomes.append({"kind": kind, **outcome})
    return {"status": BA_STATES["procedure"], "record_id": record, "procedure_id": record,
            "procedure_status": stage, "last_updated": ba_timestamp(updated),
            "procurement_notice_id": notice,
            "submission_deadline": ba_timestamp(deadline) if deadline != "_" else None,
            "bid_opening": ba_timestamp(opening) if opening != "_" else None,
            "outcome_notices": outcomes}


def ba_criteria(value, seen):
    if value == "_":
        return []
    criteria = []
    previous = 0
    for entry in value.split(","):
        identifier, kind, unit, share = entry.split("-")
        if (not re.fullmatch(r"[1-9][0-9]{0,9}", identifier) or int(identifier) <= previous
                or identifier in seen or len(seen) >= 100
                or kind not in ("Price", "Warranty", "Delivery")
                or unit not in ("Currency", "Day", "Month", "Year")
                or not re.fullmatch(r"100|(?:0|[1-9][0-9]?)(?:_[0-9]{0,17}[1-9])?", share)):
            raise ValueError("Invalid or unordered e-Nabavke criterion.")
        previous = int(identifier)
        seen.add(identifier)
        criteria.append({"criterion_id": identifier, "type": kind, "value_unit_type": unit,
                         "share": share.replace("_", ".")})
    return criteria


def ba_lots(record, rows):
    # Older archives predate the criteria lookup and have nine fields per row.
    seen = set()
    with_criteria = rows[:1] == ["v2"]
    if with_criteria:
        rows = rows[1:]
    if not 1 <= len(rows) <= 100:
        raise ValueError("Invalid e-Nabavke lot count.")
    lots, unnumbered = [], []
    previous = 0
    for row in rows:
        fields = row.split("~")
        encoded = fields.pop() if with_criteria else None
        identifier, number, stage, amount, deadline, opening, documents, complaint, codes = fields
        if (not re.fullmatch(r"[1-9][0-9]{0,9}", identifier) or int(identifier) <= previous
                or not re.fullmatch(r"_|0|[1-9][0-9]{0,9}", number)
                or stage not in ("Draft", "Announced", "Terminated", "Awarded")
                or not re.fullmatch(r"_|(?:0|[1-9][0-9]{0,19})(?:_[0-9]{0,17}[1-9])?", amount)
                or complaint not in ("0", "1")):
            raise ValueError("Invalid or unordered e-Nabavke lot.")
        previous = int(identifier)
        cpv = []
        if codes != "_":
            for entry in codes.split(","):
                if not re.fullmatch(r"[0-9]{8}-[0-9][01]", entry) or (cpv and entry[:-1] <= cpv[-1]["code"]):
                    raise ValueError("Invalid or unordered CPV code.")
                cpv.append({"code": entry[:-1], "is_main": entry[-1] == "1"})
        lot = {"lot_id": identifier, "number": None if number == "_" else int(number), "status": stage,
               "estimated_value": None if amount == "_" else amount.replace("_", "."),
               "submission_deadline": None if deadline == "_" else ba_timestamp(deadline),
               "bid_opening": None if opening == "_" else ba_timestamp(opening),
               "documentation_deadline": None if documents == "_" else ba_timestamp(documents),
               "has_complaint": complaint == "1", "cpv_codes": cpv}
        if with_criteria:
            lot["criteria"] = ba_criteria(encoded, seen)
        (unnumbered if number == "_" else lots).append(lot)
    return {"status": BA_STATES["lots"], "record_id": record, "procedure_id": record,
            "lots": lots, "unnumbered_rows": unnumbered}


def ba_observation(value):
    if not isinstance(value, str):
        raise ValueError("Invalid e-Nabavke observation.")
    kind, record, *fields = value.split(".")
    if kind not in BA_STATES or not re.fullmatch(r"[1-9][0-9]{0,9}", record):
        raise ValueError("Invalid e-Nabavke record.")
    if kind == "procedure":
        return ba_procedure(value)
    if kind == "lots":
        return ba_lots(record, fields)
    stamp, updated, *details = fields
    result = {"status": BA_STATES[kind], "record_id": record, "last_updated": ba_timestamp(updated)}
    if kind == "contract":
        authority, supplier, amount = details
        if (any(not re.fullmatch(r"[1-9][0-9]{0,9}", item) for item in (authority, supplier))
                or not re.fullmatch(r"(?:0|[1-9][0-9]{0,19})(?:_[0-9]{0,17}[1-9])?", amount)):
            raise ValueError("Invalid e-Nabavke contract.")
        result.update(contract_date=ba_timestamp(stamp), contracting_authority_id=authority,
                      supplier_group_id=supplier, value=amount.replace("_", "."))
    else:
        number, procedure = details
        if (not re.fullmatch(r"[0-9]{1,10}(?:-[0-9]{1,10}){2,7}/[0-9]{2,4}", number)
                or not re.fullmatch(r"[1-9][0-9]{0,9}", procedure)):
            raise ValueError("Invalid e-Nabavke notice.")
        result.update(announced=ba_timestamp(stamp), number=number, procedure_id=procedure)
    return result


def ba_event(value):
    sequence, record = value.split(".", 1)
    if not re.fullmatch(r"[1-9][0-9]{0,8}", sequence):
        raise ValueError("Invalid e-Nabavke observation number.")
    return {"sequence": int(sequence), **ba_observation(record)}


HK_SOURCE = "DATA.GOV.HK · Planning Applications Considered by the Town Planning Board · © Town Planning Board, Hong Kong SAR Government"
HK_DECISIONS = (
    "Agreed", "Approved", "Approved/Agreed", "Approved on a temporary basis", "Approved with condition(s)",
    "Approved with condition(s) on a temporary basis", "Deferred", "Deferred by Town Planning Board",
    "Not agreed", "Not to consider",
    "Partially agreed", "Partially approved", "Partially approved/Partially agreed", "Rejected", "Rejected/Not agreed",
)


DATED_SOURCES = {"bn": "judiciary", "sm": "upte", "hk": "tpb", "jm": "gojep"}
SEQUENCED_SOURCES = {**DATED_SOURCES, "lu": "petition"}
LU_STAGES = {
    "Collecte des signatures": "Collecting signatures",
    "Seuil non atteint": "Threshold not reached",
    "Vérification des signatures": "Verifying signatures",
    "Pétition discutée en débat public": "Discussed in public debate",
}


LU_FIELDS = ("filing_date", "collection_start", "electronic_signatures", "valid_signatures", "threshold")


def petition_observation(code, details):
    fields = [details[key] for key in LU_FIELDS]
    value = ".".join([code, *("~" if field is None else str(field) for field in fields)])
    parsed = sequenced_event("lu", "1." + value)
    if any(type(parsed[key]) is not type(details[key]) or parsed[key] != details[key] for key in LU_FIELDS):
        raise ValueError("Invalid petition details.")
    return value


def sequenced_event(country, value):
    if country != "lu":
        return dated_event(country, value)
    parts = value.split(".")
    if (len(parts) not in (2, 7) or not re.fullmatch(r"[1-9][0-9]{0,8}", parts[0])
            or parts[1] not in PUBLIC_STATES[country]):
        raise ValueError("Invalid Luxembourg petition observation.")
    event = {"sequence": int(parts[0]), "status": PUBLIC_STATES[country][parts[1]],
             **dict.fromkeys(LU_FIELDS)}
    if len(parts) == 2:
        return event
    for key, raw in zip(LU_FIELDS[:2], parts[2:4]):
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", raw):
            raise ValueError("Invalid petition date.")
        event[key] = date.fromisoformat(raw).isoformat()
    if event["collection_start"] < event["filing_date"]:
        raise ValueError("Invalid petition timeline.")
    for key, raw in zip(LU_FIELDS[2:], parts[4:]):
        if raw == "~" and key != "threshold":
            continue
        if not re.fullmatch(r"0|[1-9][0-9]{0,8}", raw):
            raise ValueError("Invalid signature count.")
        event[key] = int(raw)
    if not event["threshold"] or all(event[key] is None for key in LU_FIELDS[2:4]):
        raise ValueError("Missing petition counts.")
    return event


def hk_event(value):
    return dated_event("hk", value)


def dated_event(country, value):
    if country in ("sm", "bn"):
        match = re.fullmatch(r"([1-9][0-9]{0,8})\.([0-9]{4}-[0-9]{2}-[0-9]{2})\.([0-9a-f]{64})", value)
        if not match:
            raise ValueError("Invalid dated PDF observation.")
        return {"sequence": int(match[1]), "status": PUBLIC_LABELS[country][0],
                ("decision_date" if country == "bn" else "publication_date"): date.fromisoformat(match[2]).isoformat(), "pdf_sha256": match[3]}
    section = None
    if country == "hk" and value.endswith((".S16", ".S17", ".S12A")):
        value, section = value.rsplit(".", 1)
    match = re.fullmatch(r"([1-9][0-9]{0,8})\.([a-z-]+)\.([0-9]{4}-[0-9]{2}-[0-9]{2})", value)
    if not match or match[2] not in PUBLIC_STATES[country]:
        raise ValueError("Invalid dated public observation.")
    event = {"sequence": int(match[1]), "status": PUBLIC_STATES[country][match[2]],
             "decision_date": date.fromisoformat(match[3]).isoformat()}
    if section:
        event["section"] = section
    return event


BE_STATES = ("Instruction", "Octroyé", "Refusé", "Recours")


def be_event(value):
    match = re.fullmatch(r"([1-9][0-9]{0,8})\.([a-z-]+)\.([0-9]{4}-[0-9]{2}-[0-9]{2}|none)", value)
    if not match or match[2] not in PUBLIC_STATES["be"]:
        raise ValueError("Invalid Brussels permit observation.")
    return {"sequence": int(match[1]), "status": PUBLIC_STATES["be"][match[2]],
            "notification_date": None if match[3] == "none" else date.fromisoformat(match[3]).isoformat()}


MZ_SOURCE = "Instituto Nacional de Tecnologias de Informação e Comunicação (INTIC)"
MZ_URL = "https://intic.gov.mz/registo-e-licenciamento/"
MZ_STATE = "Listed as a licensed cloud service provider in the INTIC register"


def mz_snapshot(edition, rows):
    if not isinstance(edition, str) or not re.fullmatch(r"[0-9]{4}-(?:0[1-9]|1[0-2])", edition):
        raise ValueError("Invalid INTIC edition.")
    if not isinstance(rows, list) or not rows:
        raise ValueError("Expected INTIC provider rows.")
    locations = []
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"category", "location"}:
            raise ValueError("Invalid INTIC row.")
        location = row["location"]
        fields = [row["category"]]
        if location is not None or len(rows) != 1:
            fields.append(location)
        for field in fields:
            if not isinstance(field, str) or not field or not field.isprintable() or field != " ".join(field.split()):
                raise ValueError("Invalid INTIC category or location.")
        locations.append(location or "")
    if locations != sorted(set(locations)):
        raise ValueError("INTIC locations must be unique and ordered.")
    raw = json.dumps([edition, rows], ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    if len(raw) > 32768:
        raise ValueError("INTIC observation too large.")
    return urlsafe_b64encode(raw).decode().rstrip("=")


def mz_event(value):
    sequence, _, payload = value.partition(".")
    if not re.fullmatch(r"[1-9][0-9]{0,8}", sequence) or not re.fullmatch(r"[A-Za-z0-9_-]{1,43691}", payload):
        raise ValueError("Invalid INTIC event.")
    raw = urlsafe_b64decode(payload + "=" * (-len(payload) % 4))
    data = json.loads(raw.decode())
    if not isinstance(data, list) or len(data) != 2 or mz_snapshot(*data) != payload:
        raise ValueError("Invalid INTIC snapshot.")
    return {"sequence": int(sequence), "status": MZ_STATE, "register_edition": data[0], "licence_rows": data[1]}


GEBIZ_STATE = "GeBIZ tender result observed"
GEBIZ_SOURCE = "Ministry of Finance · Government Procurement via GeBIZ"
GEBIZ_URL = "https://data.gov.sg/datasets/d_acde1106003906a75c3fa052592f2fcb/view"


def gebiz_amount(value):
    """Keep exact decimal amounts and ignore formatting-only changes."""
    if value is None or value == "":
        return None
    if type(value) not in (int, float, str) or not re.fullmatch(r"[0-9]{1,30}(?:\.[0-9]{1,20})?", str(value)):
        raise ValueError("Invalid GeBIZ award amount.")
    whole, _, fraction = str(value).partition(".")
    fraction = fraction.rstrip("0")
    return str(int(whole)) + ("." + fraction if fraction else "")


def gebiz_snapshot(rows):
    if not isinstance(rows, list) or not 1 <= len(rows) <= 100:
        raise ValueError("Expected complete GeBIZ results.")
    width = len(rows[0]) if isinstance(rows[0], list) else 0
    ids = set()
    for row in rows:
        if not isinstance(row, list) or width not in (2, 4, 6, 8) or len(row) != width:
            raise ValueError("Invalid GeBIZ result row.")
        if width == 8:
            if (not row[6] or not isinstance(row[7], str)
                    or not re.fullmatch(r"[1-9][0-9]*", row[7]) or row[7] in ids):
                raise ValueError("Invalid GeBIZ row identity.")
            ids.add(row[7])
        if width >= 4 and gebiz_amount(row[3]) != row[3]:
            raise ValueError("Expected a canonical GeBIZ award amount.")
        for field in row:
            if field is not None and (not isinstance(field, str) or not field or
                                      len(field) > 500 or not field.isprintable()):
                raise ValueError("Invalid GeBIZ result field.")
    ordered = sorted(rows, key=lambda row: tuple(field or "" for field in row))
    raw = json.dumps(ordered, ensure_ascii=False, separators=(",", ":")).encode()
    return urlsafe_b64encode(raw).decode().rstrip("=")


def gebiz_event(value):
    sequence, _, payload = value.partition(".")
    if not re.fullmatch(r"[1-9][0-9]{0,8}", sequence) or not re.fullmatch(r"[A-Za-z0-9_-]{1,835000}", payload):
        raise ValueError("Invalid GeBIZ event.")
    rows = json.loads(urlsafe_b64decode(payload + "=" * (-len(payload) % 4)).decode())
    if gebiz_snapshot(rows) != payload:
        raise ValueError("Invalid GeBIZ snapshot.")
    results = []
    for row in rows:
        result = {"tender_detail_status": row[0], "award_date": row[1]}
        if len(row) >= 4:
            result.update(agency=row[2], awarded_amt=row[3], currency="SGD")
        if len(row) >= 6:
            result.update(supplier_name=row[4], tender_description=row[5])
        if len(row) == 8:
            result.update(tender_no=row[6], row_id=row[7])
        results.append(result)
    return {"sequence": int(sequence), "status": GEBIZ_STATE, "record_count": len(rows), "results": results}


GW_SOURCE = "Guinea-Bissau · DGCP"
GW_URL = "https://dgcp.mef.gw/concursos/concursos-lancados"
GW_STATES = {"award": "Award listed in DGCP register", "contract": "Contract listed in DGCP register"}


def gw_observation(value):
    if not isinstance(value, str):
        raise ValueError("Invalid DGCP observation.")
    stage, amount, opened, registered, supplier, *contract = value.split(".")
    if (stage not in GW_STATES or len(contract) != (4 if stage == "contract" else 0)
            or not re.fullmatch(r"[a-f0-9]{64}", supplier)):
        raise ValueError("Invalid DGCP observation.")
    amounts = [amount]
    dates = [opened, registered]
    output = {"status": GW_STATES[stage], "award_fcfa": amount, "opening_date": opened,
              "registration_date": registered, "supplier_digest": supplier}
    if contract:
        number, signed, visa, total = contract
        if not re.fullmatch(r"[0-9]{1,10}/DGCP/2025", number):
            raise ValueError("Invalid DGCP contract number.")
        amounts.append(total)
        dates.extend((signed, visa))
        output.update(contract_number=number, contract_date=signed, visa_date=visa, contract_fcfa=total)
    if (any(not re.fullmatch(r"[1-9][0-9]{0,17}", amount) for amount in amounts)
            or any(date.fromisoformat(day).isoformat() != day for day in dates)):
        raise ValueError("Invalid DGCP details.")
    return output


def gw_event(value):
    sequence, procurement = value.split(".", 1)
    if not re.fullmatch(r"[1-9][0-9]{0,8}", sequence):
        raise ValueError("Invalid DGCP observation number.")
    return {"sequence": int(sequence), **gw_observation(procurement)}


NI_SOURCE = "Nicaragua · La Gaceta"
NI_URL = "https://www.lagaceta.gob.ni/Consultas"
NI_STATES = {"Publicado": "Notice published (Publicado)"}
NI_DETAILS = ("intake_date", "procedure_type", "edition_issue", "edition_date",
              "issue_mismatch", "date_mismatch")


def ni_publication(stage, issue, day, errata, intake, procedure, edition_issue, edition_date):
    encoded = urlsafe_b64encode(procedure.encode()).decode().rstrip("=")
    return ".".join((stage, issue, day, errata, intake, encoded, edition_issue, edition_date))


def ni_observation(value):
    if not isinstance(value, str):
        raise ValueError("Invalid La Gaceta observation.")
    parts = value.split(".")
    if len(parts) not in (4, 8):
        raise ValueError("Invalid La Gaceta observation.")
    stage, issue, day, errata = parts[:4]
    if (stage not in NI_STATES or not re.fullmatch(r"[1-9][0-9]{0,7}", issue)
            or date.fromisoformat(day).isoformat() != day
            or not re.fullmatch(r"-|[1-9][0-9]{0,7}(?:/[0-9]{4}-[0-9]{2}-[0-9]{2})?", errata)):
        raise ValueError("Invalid La Gaceta observation.")
    if "/" in errata:
        date.fromisoformat(errata.split("/")[1])
    result = {"status": NI_STATES[stage], "issue": issue, "publication_date": day, "errata": errata,
              **dict.fromkeys(NI_DETAILS)}
    if len(parts) == 4:
        return result
    intake, encoded, edition_issue, edition_date = parts[4:]
    if (date.fromisoformat(intake).isoformat() != intake
            or date.fromisoformat(edition_date).isoformat() != edition_date
            or not re.fullmatch(r"[1-9][0-9]{0,7}", edition_issue)
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,512}", encoded)):
        raise ValueError("Invalid La Gaceta details.")
    procedure = urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)).decode()
    if (not procedure.isprintable() or " ".join(procedure.split()) != procedure
            or ni_publication(stage, issue, day, errata, intake, procedure, edition_issue, edition_date) != value):
        raise ValueError("Invalid La Gaceta procedure.")
    result.update(intake_date=intake, procedure_type=procedure, edition_issue=edition_issue,
                  edition_date=edition_date, issue_mismatch=issue != edition_issue,
                  date_mismatch=day != edition_date)
    return result


def ni_event(value):
    sequence, publication = value.split(".", 1)
    if not re.fullmatch(r"[1-9][0-9]{0,8}", sequence):
        raise ValueError("Invalid La Gaceta observation number.")
    return {"sequence": int(sequence), **ni_observation(publication)}


PUBLIC_SOURCES = {"cm": (CM_SOURCE, CM_URL), "ss": (SS_SOURCE, SS_URL), "dj": ("Djibouti · CNMP", CNMP_URL), "ba": (BA_SOURCE, BA_URL), "gw": (GW_SOURCE, GW_URL), "ni": (NI_SOURCE, NI_URL), "ki": (KI_SOURCE, KI_URL), "sl": (SL_SOURCE, SL_URL), **WIPO_SOURCES, "lb": (LB_SOURCE, LB_URL), "ad": (AD_SOURCE, AD_URL), "et": (ET_SOURCE, ET_URL), "us": (US_SOURCE, US_URL), "ls": (LS_SOURCE, LS_URL), "bf": (BF_SOURCE, BF_URL), "gd": (GD_SOURCE, GD_URL), "ir": (IR_SOURCE, IR_URL), "by": (BY_SOURCE, BY_URL), "kh": (KH_SOURCE, KH_URL), "sn": (SN_SOURCE, SN_URL), "tl": (TL_SOURCE, TL_URL), "gm": (GM_SOURCE, GM_URL), "sc": (SC_SOURCE, SC_URL), "mh": (MH_SOURCE, MH_URL), "sz": (SZ_SOURCE, SZ_URL), "az": (AZ_SOURCE, AZ_URL), "lc": (LC_SOURCE, LC_URL), "kw": (KW_SOURCE, KW_URL), "uz": (UZ_SOURCE, UZ_URL), "li": (LI_SOURCE, LI_URL), "lr": (LIBERIA_SOURCE, LIBERIA_URL), "kg": (KG_SOURCE, KG_URL), "bs": (BS_SOURCE, BS_URL), "xk": (KOSOVO_SOURCE, KOSOVO_URL), **COMPANY_REGISTERS, "vc": (VC_SOURCE, VC_URL), "to": (TONGA_CT_SOURCE, "https://www.revenue.gov.to/"), "bt": (BHUTAN_SOURCE, BHUTAN_URL), "mo": (MACAO_SOURCE, MACAO_URL), "la": (LAOREG_SOURCE, LAOREG_URL), "ae": (ECAS_SOURCE, ECAS_URL), "ma": (ONSSA_SOURCE, ONSSA_URL), "bd": (BANGLADESH_SOURCE, BANGLADESH_URL), "mn": (MONGOLIA_SOURCE, MONGOLIA_URL), "gh": (GHANA_SOURCE, GHANA_URL), "bh": (BAHRAIN_SOURCE, BAHRAIN_URL), "cn": (CHINA_SOURCE, CHINA_URL), "hr": (CROATIA_SOURCE, CROATIA_URL), "bw": (BOTSWANA_SOURCE, BOTSWANA_URL), "fi": (HELSINKI_SOURCE, HELSINKI_URL), "in": (CCI_SOURCE, CCI_URL),
                  "ng": (GREENBOOK_SOURCE, GREENBOOK_URL), "tr": (REKABET_SOURCE, REKABET_URL), "tw": (JOIN_SOURCE, JOIN_URL), "vn": (HUE_SOURCE, HUE_URL)}


PUBLIC_SOURCES["bn"] = ("Brunei Judiciary · Court of Appeal", "https://www.judiciary.gov.bn/category/court-of-appeal-bn/")
PUBLIC_SOURCES["lu"] = ("Luxembourg Chamber of Deputies · Public petitions", "https://www.petitiounen.lu/fr/")
PUBLIC_SOURCES["sm"] = ("UPTE · Espropri", "https://www.gov.sm/pub2/GovSM/Dipartimenti/Dipartimento-Territorio-e-Ambiente/"
                        "Ufficio-Pianificazione-Territoriale-e-per-l-Edilizia/Espropri.html")
PUBLIC_SOURCES["jm"] = ("GoJEP · Contract Award Notices", "https://www.gojep.gov.jm/epps/viewCaNotices.do")
PUBLIC_SOURCES["hk"] = (HK_SOURCE, "https://data.gov.hk/en-data/dataset/tpd-tpb1-planning-applications-considered-by-the-tpb")
PUBLIC_SOURCES["be"] = ("Brussels-Capital Region · OpenPermits", "https://openpermits.brussels/fr")
PUBLIC_SOURCES["mz"] = (MZ_SOURCE, MZ_URL)


def public_attribution(country, environment, items=()):
    if country == "lr" and environment == "prod" and items and all(
            item["id"].startswith(("ppcc-tender:", "ppcc-supplier:", "ppcc-decision:", "ppcc-buyer:",
                                   "ppcc-buyer-awards:")) for item in items):
        return {"source": LIBERIA_TENDER_SOURCE, "source_url": LIBERIA_ARCHIVE}
    if country == "ss" and environment == "prod" and items and all(
            item["id"].split(":")[-1].partition(".")[2].startswith("registration|") for item in items):
        return {"source": SS_SOURCE, "source_url": SS_PROVIDERS}
    if country == "ss" and environment == "prod" and items and all(
            item["id"].split(":")[-1].partition(".")[2].startswith("bid|") for item in items):
        return {"source": SS_SOURCE, "source_url": "https://tenderportal.ppdaa.gov.ss/"}
    if country == "sg" and environment == "prod" and items and all(item["id"].startswith("gebiz:") for item in items):
        return {"source": GEBIZ_SOURCE, "source_url": GEBIZ_URL,
                "licence_url": "https://developers.data.gov.sg/open-data-licence"}
    if country == "ir" and items and all(item["id"].split(":")[-1].startswith("invoice-lifecycle-") for item in items):
        return {"source": IR_LIFECYCLE_SOURCE, "source_url": IR_LIFECYCLE_URL}
    if country == "by" and len(items) == 1 and items[0]["id"].startswith("spt-import:"):
        return {"source": BY_SPT_SOURCE, "source_url": BY_SPT_URL, "environment_source": "operator-declared"}
    if country in ("ir", "ls") or environment == "prod" and country in PUBLIC_SOURCES:
        source, url = PUBLIC_SOURCES[country]
        return {"source": source, "source_url": url}
    return {}


PUBLIC_LABELS = {
    "cm": CM_STAGES,
    "dj": (CNMP_STATE,),
    "ba": tuple(BA_STATES.values()),
    "sg": (GEBIZ_STATE,),
    "bn": ("Judgment published",),
    "sm": ("State Congress resolution listed in land-acquisition register",),
    "jm": ("Contract award notice published",),
    "hk": HK_DECISIONS,
    "lu": tuple(LU_STAGES.values()),
    "be": BE_STATES,
    "mz": (MZ_STATE,),
    "gw": tuple(GW_STATES.values()),
    "ni": tuple(NI_STATES.values()),
    "lb": tuple(LB_STATES.values()),
    "sl": (SL_SIGNED,),
    "ad": tuple(AD_STATES.values()),
    "et": tuple(ET_STATES.values()),
    "us": ("Open", "Completed", "Canceled", "Closed"),
    "gm": (GM_LISTED,),
    "ls": (LS_ACK, LS_SPECIMEN),
    "ir": (IR_SUCCESS, IR_FAILED, *IR_LIFECYCLE.values()),
    "kh": (KH_SAMPLE, KH_ISSUED),
    "lc": (LC_MANAGED,),
    "kw": KW_EMONEY,
    "sc": (SC_STATE,),
    "az": tuple(AZ_STATES.values()),
    "mh": (MH_ACTIVE,),
    "by": (BY_ACTIVE,),
    "bf": (BF_APPROVED,),
    "gd": tuple(GD_STATES.values()),
    "sn": (SN_OUTCOME,),
    "tl": (TL_GRANT,),
    "sz": (SZ_NOTICE,),
    "uz": tuple(UZ_REISSUE.values()),
    "lr": (LIBERIA_AWARD, LIBERIA_DECISION, LIBERIA_SUPPLIER, LIBERIA_BUYER, LIBERIA_BUYER_AWARDS,
           *LIBERIA_TENDER_STATES, LIBERIA_UNPUBLISHED),
    "li": tuple(LI_TRUST.values()),
    "kg": (KG_AWARD,),
    "bs": tuple(BS_STATES.values()),
    "xk": (KOSOVO_AWARD,),
    **COMPANY_STATES,
    "to": (TONGA_CT_LISTED,),
    "vc": tuple(VC_INSURANCE.values()),
    "la": (LAOREG_LISTED,),
    "ae": (ECAS_ISSUED,),
    "ma": (ONSSA_APPROVAL, ONSSA_SUSPENDED),
    "bd": (BANGLADESH_AWARD,),
    "cn": (CHINA_CLEARANCE,),
    "bt": (BHUTAN_ACCEPTED,),
    "mo": (MACAO_AWARD,),
    "ki": (KI_AWARD,),
    "gh": (GHANA_AWARD,),
    "bh": (BAHRAIN_OPENED,),
    "bw": (BOTSWANA_APPROVAL,),
    "hr": (CROATIA_UPHELD,),
    "mn": (MONGOLIA_REACHED,),
    "ng": (GREENBOOK_ACTIVE,),
    "bb": ("Submitted", "Permitted"),
    "na": ("Under investigation", "Approved without conditions"),
    "id": ("Verifikasi", "Selesai"),
    "in": (CCI_APPROVAL,),
    "tz": ("Appeal decision listed in PPAA register",),
    "vn": HUE_STATES,
    "tt": ("CEC issued", "Ack/RFI letter recorded", "Clarification letter recorded"),
    "tr": (REKABET_APPROVAL,),
    "tw": JOIN_STATES,
    "lk": (SRI_LANKA_RTI_ORDER,),
    "ug": tuple(UGANDA_APPEAL_STATES.values()),
    "ke": tuple(KENYA_REVIEW_STATES.values()),
    "mv": tuple(MALDIVES_APPEALS.values()),
    "ch": ZURICH_STATES,
    "fi": ("PROCESSING", "READY"),
    "gy": ("EIA exemption notice published",),
    "hn": (HONDURAS_ACK,),
    "gy": ("EIA exemption notice published",),
    "mk": ("Concluded contract listed in the selected Bureau file",),
    "ph": ("Opinion listed without an applicability remark", "Opinion marked applicable",
           "Opinion marked not applicable", "Opinion listed with remarks", "Commission decision published"),
    "il": tuple(XPLAN_STAGES.values()),
    "lv": ("Construction proposal", "Design conditions stage", "Pre-construction conditions stage",
           "Construction work", "Commissioning", "In service", "Proceedings ended"),
    "au": (
        "Additional Information Requested", "Cancelled", "Deferred Commencement", "Determined",
        "Determined (Approved)", "Determined (Deferred Commencement Consent)", "Determined (Refused)",
        "In Progress", "On Exhibition", "Open", "Operational consent declined", "Operational consent issued",
        "Operational consent requested", "Pending Court Appeal", "Pending Lodgement", "Refused", "Rejected",
        "Returned", "Under Assessment", "Withdrawn",
    ),
    "nz": (
        "Application Reassigned EPA", "Application Suspended", "Application Waiting s88", "Application at Hearing",
        "Application in Process", "Application on Hold", "Awaiting assessment", "Issued - Active",
        "Issued - Inactive", "Issued - s124 Continuance", "Obj or Appeal in Process",
    ),
    "ee": ("Draft discussion", "Collecting signatures", "In parliament", "With government", "Concluded"),
    "dk": (
        "1. (eneste) behandling/Forkastet", "1. (eneste) behandling/Vedtaget", "1. beh. afbrudt/udsat",
        "1. beh./Henvist til udvalg", "2. beh. afbrudt/henvist til udvalg", "2. beh. afbrudt/udsat",
        "2. beh./Bortfaldet", "2. beh./Forkastet", "2. beh/Vedtaget", "Beretning afgivet",
        "Betænkning afgivet", "Bortfaldet", "Eneste behandling/Vedtaget", "Forkastet", "Fremsat",
        "Fremsat/henvist til udvalg", "Tilbagetaget", "Vedtaget",
    ),
}


def status_code(label):
    text = label.casefold().replace("æ", "ae")
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


PUBLIC_STATES = {country: {status_code(label): label for label in labels} for country, labels in PUBLIC_LABELS.items()}


def fixed_alias(alias):
    return (isinstance(alias, str) and re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,31}", alias)
            and alias != "public-example" and not re.fullmatch(r"(?:pan-|crc)?[0-9]+", alias))
