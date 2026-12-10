"""Superadmin CRM LeadsCRUD payload builder and resilient HTTP sync client."""

from datetime import datetime, timezone
import json
import logging
import os
import re
from typing import Any

import requests

logger = logging.getLogger(__name__)

DEFAULT_CRM_API_URL = "https://backend.crmfarm.in/crmfarmsa/superadmin/LeadsCRUD/"
CRM_REQUEST_TIMEOUT_SECONDS = 15

VALID_PRODUCT_KEYS = ("education", "it", "retail", "real-estate", "people")
ASSESSMENT_BANDS = ("WELL CONNECTED", "PARTLY CONNECTED", "MOSTLY MANUAL")

DIAL_CODE_TO_ISO: dict[str, str] = {
    "1": "US",
    "7": "RU",
    "20": "EG",
    "27": "ZA",
    "30": "GR",
    "31": "NL",
    "32": "BE",
    "33": "FR",
    "34": "ES",
    "36": "HU",
    "39": "IT",
    "40": "RO",
    "41": "CH",
    "43": "AT",
    "44": "GB",
    "45": "DK",
    "46": "SE",
    "47": "NO",
    "48": "PL",
    "49": "DE",
    "51": "PE",
    "52": "MX",
    "53": "CU",
    "54": "AR",
    "55": "BR",
    "56": "CL",
    "57": "CO",
    "58": "VE",
    "60": "MY",
    "61": "AU",
    "62": "ID",
    "63": "PH",
    "64": "NZ",
    "65": "SG",
    "66": "TH",
    "81": "JP",
    "82": "KR",
    "84": "VN",
    "86": "CN",
    "90": "TR",
    "91": "IN",
    "92": "PK",
    "93": "AF",
    "94": "LK",
    "95": "MM",
    "98": "IR",
    "211": "SS",
    "212": "MA",
    "213": "DZ",
    "216": "TN",
    "218": "LY",
    "220": "GM",
    "221": "SN",
    "222": "MR",
    "223": "ML",
    "224": "GN",
    "225": "CI",
    "226": "BF",
    "227": "NE",
    "228": "TG",
    "229": "BJ",
    "230": "MU",
    "231": "LR",
    "232": "SL",
    "233": "GH",
    "234": "NG",
    "235": "TD",
    "236": "CF",
    "237": "CM",
    "238": "CV",
    "239": "ST",
    "240": "GQ",
    "241": "GA",
    "242": "CG",
    "243": "CD",
    "244": "AO",
    "245": "GW",
    "246": "IO",
    "248": "SC",
    "249": "SD",
    "250": "RW",
    "251": "ET",
    "252": "SO",
    "253": "DJ",
    "254": "KE",
    "255": "TZ",
    "256": "UG",
    "257": "BI",
    "258": "MZ",
    "260": "ZM",
    "261": "MG",
    "262": "RE",
    "263": "ZW",
    "264": "NA",
    "265": "MW",
    "266": "LS",
    "267": "BW",
    "268": "SZ",
    "269": "KM",
    "291": "ER",
    "297": "AW",
    "298": "FO",
    "299": "GL",
    "350": "GI",
    "351": "PT",
    "352": "LU",
    "353": "IE",
    "354": "IS",
    "355": "AL",
    "356": "MT",
    "357": "CY",
    "358": "FI",
    "359": "BG",
    "370": "LT",
    "371": "LV",
    "372": "EE",
    "373": "MD",
    "374": "AM",
    "375": "BY",
    "376": "AD",
    "377": "MC",
    "378": "SM",
    "380": "UA",
    "381": "RS",
    "382": "ME",
    "383": "XK",
    "385": "HR",
    "386": "SI",
    "387": "BA",
    "389": "MK",
    "420": "CZ",
    "421": "SK",
    "423": "LI",
    "501": "BZ",
    "502": "GT",
    "503": "SV",
    "504": "HN",
    "505": "NI",
    "506": "CR",
    "507": "PA",
    "508": "PM",
    "509": "HT",
    "590": "GP",
    "591": "BO",
    "592": "GY",
    "593": "EC",
    "594": "GF",
    "595": "PY",
    "596": "MQ",
    "597": "SR",
    "598": "UY",
    "599": "CW",
    "670": "TL",
    "673": "BN",
    "674": "NR",
    "675": "PG",
    "676": "TO",
    "677": "SB",
    "678": "VU",
    "679": "FJ",
    "680": "PW",
    "681": "WF",
    "685": "WS",
    "686": "KI",
    "687": "NC",
    "688": "TV",
    "689": "PF",
    "691": "FM",
    "692": "MH",
    "850": "KP",
    "852": "HK",
    "853": "MO",
    "855": "KH",
    "856": "LA",
    "880": "BD",
    "886": "TW",
    "960": "MV",
    "961": "LB",
    "962": "JO",
    "963": "SY",
    "964": "IQ",
    "965": "KW",
    "966": "SA",
    "967": "YE",
    "968": "OM",
    "970": "PS",
    "971": "AE",
    "972": "IL",
    "973": "BH",
    "974": "QA",
    "975": "BT",
    "976": "MN",
    "977": "NP",
    "992": "TJ",
    "993": "TM",
    "994": "AZ",
    "995": "GE",
    "996": "KG",
    "998": "UZ",
    "1242": "BS",
    "1246": "BB",
    "1268": "AG",
    "1473": "GD",
    "1671": "GU",
    "1758": "LC",
    "1767": "DM",
    "1784": "VC",
    "1868": "TT",
    "1869": "KN",
    "1876": "JM",
}


def _clean_str(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _pick_str(data: dict[str, Any], *keys: str, default: str = "") -> str:
    for key in keys:
        val = _clean_str(data.get(key))
        if val:
            return val
    return default


def normalize_product_key(
    raw_product: str = "", interest: str = "", topic: str = ""
) -> str:
    """Resolve raw product, interest, or topic text into a canonical Pegatto product key."""
    cleaned = _clean_str(raw_product).lower()
    if cleaned in VALID_PRODUCT_KEYS:
        return cleaned
    if cleaned.startswith("pegatto-"):
        stripped = cleaned[len("pegatto-") :]
        if stripped in VALID_PRODUCT_KEYS:
            return stripped

    combined = f"{cleaned} {_clean_str(interest)} {_clean_str(topic)}".lower()
    if re.search(r"\bit\b", combined) or "information tech" in combined:
        return "it"
    if "retail" in combined:
        return "retail"
    if "real" in combined:
        return "real-estate"
    if (
        "people" in combined
        or re.search(r"\bhr\b", combined)
        or "hrms" in combined
        or "human" in combined
    ):
        return "people"
    return "education"


def _resolve_partner_product_key(partner_type: str) -> str:
    lower = partner_type.lower()
    if "training" in lower or "education" in lower or "institute" in lower:
        return "education"
    if re.search(r"\bhr\b", lower) or "hrms" in lower or "people" in lower:
        return "people"
    if "retail" in lower:
        return "retail"
    if "real estate" in lower or "real-estate" in lower:
        return "real-estate"
    return "it"


def to_iso_country_code(country_code: str = "", mobile_country_id: str = "") -> str:
    """Convert a dial code or ISO-2 hint into an uppercase 2-letter ISO code (default IN)."""
    mobile_iso = _clean_str(mobile_country_id)
    if re.fullmatch(r"[A-Za-z]{2}", mobile_iso):
        return mobile_iso.upper()

    candidate = _clean_str(country_code) or mobile_iso
    if not candidate:
        return "IN"
    if re.fullmatch(r"[A-Za-z]{2}", candidate):
        return candidate.upper()

    digits = re.sub(r"\D", "", candidate)
    if not digits:
        return "IN"
    return DIAL_CODE_TO_ISO.get(digits, "IN")


def extract_lead_id(data: Any) -> str | None:
    """Extract a CRM lead or partner identifier from diverse LeadsCRUD response payloads."""
    if not isinstance(data, dict):
        return None

    partner = data.get("Partner")
    candidates = [
        data.get("id"),
        data.get("LeadId"),
        partner.get("Partner_Id") if isinstance(partner, dict) else None,
        partner.get("id") if isinstance(partner, dict) else None,
        data.get("Partner_Id"),
    ]
    for candidate in candidates:
        if (
            candidate is not None
            and not isinstance(candidate, bool)
            and str(candidate).strip() != ""
        ):
            return str(candidate).strip()
    return None


def format_crm_error_message(data: Any, status_code: int) -> str:
    """Format JSON validation maps, arrays, or HTML error strings from CRM upstream."""
    if isinstance(data, str) and data.strip():
        return data.strip()

    if isinstance(data, list):
        return "; ".join(
            json.dumps(item) if isinstance(item, (dict, list)) else str(item)
            for item in data
        )

    if isinstance(data, dict):
        for key in ("detail", "message", "error"):
            val = data.get(key)
            if val:
                return val if isinstance(val, str) else json.dumps(val)

        field_errors = []
        for field, errs in data.items():
            if errs is None:
                continue
            if isinstance(errs, list):
                rendered = ", ".join(str(item) for item in errs)
            elif isinstance(errs, dict):
                rendered = json.dumps(errs)
            else:
                rendered = str(errs)
            field_errors.append(f"{field}: {rendered}")

        joined = "; ".join(field_errors).strip()
        if joined:
            return joined

    return f"HTTP {status_code} error from CRM"


def _compute_assessment_band(score: int, raw_band: Any) -> str:
    normalized = _clean_str(raw_band).upper()
    if normalized in ASSESSMENT_BANDS:
        return normalized
    if score >= 8:
        return "WELL CONNECTED"
    if score >= 4:
        return "PARTLY CONNECTED"
    return "MOSTLY MANUAL"


def _safe_int(value: Any, default: int) -> int:
    if value is None or isinstance(value, bool):
        return default
    if isinstance(value, str) and not value.strip():
        return default
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _build_assessment_details(
    data: dict[str, Any], include_demo: bool, timestamp: str
) -> dict[str, Any]:
    score = _safe_int(data.get("score"), 0)
    raw_max = data.get("max_score") if data.get("max_score") is not None else data.get("maxScore")
    max_score = _safe_int(raw_max, 10) or 10
    band = _compute_assessment_band(score, data.get("band"))

    raw_gaps = data.get("gap_findings")
    if raw_gaps is None:
        raw_gaps = data.get("gapFindings")
    gaps = []
    if isinstance(raw_gaps, list):
        for gap in raw_gaps:
            if isinstance(gap, dict):
                gaps.append(
                    {
                        "question": _pick_str(gap, "questionText", "question_text", "question"),
                        "diagnosis": _clean_str(gap.get("diagnosis")),
                    }
                )
            elif isinstance(gap, str):
                gaps.append({"question": gap, "diagnosis": ""})

    raw_answers = data.get("answers")
    answers = []
    if isinstance(raw_answers, list):
        for ans in raw_answers:
            if isinstance(ans, dict):
                pts = ans.get("score") if "score" in ans else ans.get("pts", 0)
                answers.append(
                    {
                        "q": _pick_str(ans, "questionText", "question_text", "q", "question"),
                        "a": _pick_str(
                            ans, "selectedOptionText", "selected_option_text", "a", "answer"
                        ),
                        "pts": pts,
                    }
                )

    details: dict[str, Any] = {
        "score": score,
        "max_score": max_score,
        "band": band,
        "gap_count": len(gaps),
        "gaps": gaps,
        "answers": answers,
    }
    if include_demo or bool(data.get("requested_demo") or data.get("requestedDemo")):
        details["requested_demo"] = True
        details["demo_requested_at"] = (
            _pick_str(data, "demo_requested_at", "demoRequestedAt") or timestamp
        )
    return details


def _normalize_lead_source(kind: str) -> tuple[str, bool]:
    cleaned = _clean_str(kind).lower()
    if cleaned in ("contact", "contact_page"):
        return "contact_page", False
    if cleaned == "product_enquiry":
        return "product_enquiry", False
    if cleaned in ("assessment", "process_assessment"):
        return "process_assessment", False
    if cleaned == "assessment_demo":
        return "process_assessment", True
    if cleaned == "partner_registration":
        return "partner_registration", False
    return cleaned or "contact_page", False


def build_crm_lead_payload(
    kind: str, data: dict[str, Any], submitted_at: str | None = None
) -> dict[str, Any]:
    """Build a Superadmin LeadsCRUD payload matching buildFoyertechCrmPayload.ts 1:1."""
    payload_data = data or {}
    source, is_demo = _normalize_lead_source(kind)
    is_partner = source == "partner_registration"
    timestamp = (
        submitted_at
        or _pick_str(payload_data, "submitted_at", "submittedAt")
        or datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    )

    raw_company = _pick_str(
        payload_data, "company_name", "companyName", "company", "submitter_company"
    )
    partner_type = _pick_str(payload_data, "partner_type", "partnerType")
    company_name = raw_company if raw_company else (partner_type if is_partner else "")

    full_name = _pick_str(payload_data, "full_name", "fullName", "name", "submitter_name")
    if not full_name and is_demo:
        full_name = company_name
    name_parts = full_name.split()
    first_name = name_parts[0] if name_parts else ""
    last_name = " ".join(name_parts[1:]) if len(name_parts) > 1 else None

    explicit_product = _pick_str(payload_data, "product_key", "productKey", "product")
    if is_partner and not explicit_product:
        product_key = _resolve_partner_product_key(partner_type)
    else:
        product_key = normalize_product_key(
            raw_product=explicit_product,
            interest=_pick_str(payload_data, "interest"),
            topic=_pick_str(payload_data, "topic"),
        )

    page_url = _pick_str(payload_data, "page_url", "pageUrl")
    phone = _pick_str(payload_data, "phone", "submitter_phone")
    email = _pick_str(payload_data, "email", "submitter_email").lower()
    country_code = _pick_str(payload_data, "country_code", "countryCode")
    mobile_country_id = _pick_str(
        payload_data, "mobile_country_id", "mobileCountryId", "MobileCountry_Id"
    )

    if source == "process_assessment":
        details = _build_assessment_details(payload_data, is_demo, timestamp)
    elif source == "contact_page":
        details = {
            "topic": _pick_str(payload_data, "topic", "interest"),
            "team_size": _pick_str(payload_data, "team_size", "teamSize") or None,
            "message": _pick_str(payload_data, "message"),
        }
    elif is_partner:
        agreed = (
            payload_data["agreed_to_contact"]
            if "agreed_to_contact" in payload_data
            else (
                payload_data["agreedToContact"]
                if "agreedToContact" in payload_data
                else payload_data.get("agreeToContact", False)
            )
        )
        raw_message = _pick_str(payload_data, "message")
        details = {
            "topic": "Partner Program Registration",
            "partner_type": partner_type,
            "agreed_to_contact": bool(agreed),
            "message": (
                raw_message
                or f"Partner Program Registration — Partner Type: {partner_type}"
            ),
        }
    else:
        details = {
            "topic": _pick_str(payload_data, "topic", "interest"),
            "message": _pick_str(payload_data, "message"),
        }

    lead_json_envelope = {
        "source": source,
        "product": product_key,
        "page_url": page_url,
        "submitted_at": timestamp,
        "details": details,
    }

    return {
        "Salutation": None,
        "LeadFirstName": first_name,
        "LeadLastName": last_name,
        "LeadType": None,
        "Pincode": None,
        "CompanyName": company_name,
        "PhoneNo": phone,
        "EmailId": email,
        "WebsiteURL": None,
        "BuildingDoorNo": None,
        "StreetName": None,
        "AreaName": None,
        "City": None,
        "State": None,
        "Country": None,
        "LeadScore": None,
        "Lead_Stage": None,
        "Recommaned_Action": None,
        "Lead_Status": None,
        "LifeCycleStage": None,
        "Maps": "",
        "LeadDescription": None,
        "Notes": (
            "Partner registration via website"
            if is_partner
            else "Direct customer enquiry"
        ),
        "Mobile_No": None,
        "LeadMLQStatus": False,
        "LeadMLQuestions": {},
        "LeadSLQStatus": False,
        "LeadSLQuestions": {},
        "LeadQualifyStatus": False,
        "Lead_Owner": None,
        "Job_Title": None,
        "Job_Role": None,
        "Designation": None,
        "Decissionmaker": False,
        "Yrs_of_Experience": None,
        "LeadNoOfEmployees": None,
        "Lead_Industry": None,
        "LeadCompanyTurnOver": None,
        "Head_Quarter": None,
        "LeadLocation": None,
        "Year_of_Founded": None,
        "Organization_structure": None,
        "LeadSource": "Website",
        "Budget_Availability": None,
        "Budget": None,
        "Level_of_detail_provided": None,
        "Previous_purchases": None,
        "Campaign_Id": None,
        "ContactId": None,
        "Callconnected": False,
        "MobileCountry_Id": to_iso_country_code(country_code, mobile_country_id),
        "Deal_Created": False,
        "LeadGrowth": None,
        "prediction": None,
        "Is_Deleted": False,
        "Partner_Or_Customer_Leads": "Partner" if is_partner else "Lead",
        "Lead_Json": lead_json_envelope,
        "Company_status": False,
        "MQL_Qualified_Date": None,
        "SQL_Qualified_Date": None,
        "Ratings": None,
        "Tags": [] if is_partner else ["Customer", "Website"],
        "Source_Details": (
            "Partner Program Registration" if is_partner else "Website enquiry"
        ),
        "Prefered_Contact_Method": None,
        "Fax": None,
        "LinkedIn_Profile": None,
        "Twitter_Profile": None,
        "Date_Of_Birth": None,
        "Organization_Id": None,
        "Lead_Owner_Id": None,
        "Created_By": None,
        "Updated_By": None,
        "File": None,
        "FileName": None,
        "Customer_Id": None,
        "Partner_Id": None,
    }


def send_lead_to_crm(
    payload: dict[str, Any],
    *,
    endpoint: str | None = None,
    timeout: int | float = CRM_REQUEST_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    """POST a structured lead payload to Superadmin LeadsCRUD without raising exceptions."""
    url = (
        (endpoint or "").strip()
        or (os.getenv("PEGATTO_CRM_API_URL") or "").strip()
        or DEFAULT_CRM_API_URL
    )

    try:
        response = requests.post(
            url,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=timeout,
        )
    except Exception as exc:
        logger.warning("CRM lead sync request failed: %s", exc)
        return {
            "success": False,
            "crm_lead_id": None,
            "error": str(exc),
            "status_code": None,
        }

    try:
        response_data: Any = response.json()
    except ValueError:
        response_data = response.text or ""

    if not (200 <= response.status_code < 300):
        error_msg = format_crm_error_message(response_data, response.status_code)
        logger.warning(
            "CRM lead sync returned HTTP %s: %s", response.status_code, error_msg
        )
        return {
            "success": False,
            "crm_lead_id": None,
            "error": error_msg,
            "status_code": response.status_code,
        }

    return {
        "success": True,
        "crm_lead_id": extract_lead_id(response_data),
        "error": None,
        "status_code": response.status_code,
    }
