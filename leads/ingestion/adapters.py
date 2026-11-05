"""
leads/ingestion/adapters.py
────────────────────────────
Source-specific payload normalizers.

Each adapter takes a raw, source-specific payload dict and returns
a clean, standardized dict ready to pass into `ingest_lead()`.

Supported adapters:
  - normalize_facebook()       — Facebook Lead Ads webhook payload
  - normalize_google()         — Google Ads Lead Form webhook payload
  - normalize_whatsapp()       — WhatsApp webhook (Cloud API / gateway)
  - normalize_form()           — Generic website / landing-page form POST
  - normalize_registration()   — User registration event
  - normalize_instagram_dm()   — Instagram DM lead
  - normalize_messenger()      — Facebook Messenger lead
  - normalize_linkedin()       — LinkedIn Lead Gen Form
  - normalize_youtube()        — YouTube comment / CTA lead
  - normalize_chatbot()        — Chatbot session lead
  - normalize_ai_agent()       — AI Agent captured lead
  - normalize_csv_row()        — Single CSV row dict
  - normalize_generic()        — Passthrough (manual/api/webhook/referral/qr/phone)
"""
from __future__ import annotations

import re


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _clean(value, max_len: int = 200) -> str:
    if value is None:
        return ""
    return str(value).strip()[:max_len]


def _clean_mobile(value) -> str:
    if not value:
        return ""
    digits = re.sub(r"[^\d+]", "", str(value))
    # Normalise Indian numbers: strip leading 0, keep +91 prefix
    if digits.startswith("0") and len(digits) == 11:
        digits = digits[1:]
    return digits[:20]


def _extract_facebook_fields(field_data: list) -> dict:
    """Facebook Lead Ads field_data is [{"name": "...", "values": ["..."]}]."""
    mapping = {
        "full_name":    "name",
        "first_name":   "first_name",
        "last_name":    "last_name",
        "phone_number": "mobile",
        "email":        "email",
        "city":         "city",
        "state":        "state",
        "country":      "country",
        "zip_code":     "pincode_text",
        "company_name": "company_name",
        "job_title":    "job_title",
    }
    result: dict = {}
    for item in (field_data or []):
        key   = (item.get("name") or "").lower().replace(" ", "_")
        value = (item.get("values") or [""])[0]
        mapped = mapping.get(key)
        if mapped:
            result[mapped] = _clean(value)
    # Compose full name if only first/last provided
    if not result.get("name") and (result.get("first_name") or result.get("last_name")):
        result["name"] = f"{result.pop('first_name', '')} {result.pop('last_name', '')}".strip()
    return result


# ---------------------------------------------------------------------------
# Adapters
# ---------------------------------------------------------------------------
def normalize_facebook(payload: dict) -> dict:
    """
    Facebook Lead Ads — webhook entry payload.
    Ref: graph.facebook.com/v18.0/{leadgen_id}
    """
    field_data = payload.get("field_data") or []
    extracted  = _extract_facebook_fields(field_data)
    return {
        "source":          "facebook",
        "source_platform": "Facebook Lead Ads",
        "external_id":     _clean(payload.get("leadgen_id") or payload.get("id"), 160),
        "name":            _clean(extracted.get("name") or payload.get("name"), 160),
        "mobile":          _clean_mobile(extracted.get("mobile") or payload.get("phone_number")),
        "email":           _clean(extracted.get("email") or payload.get("email"), 254).lower(),
        "city":            _clean(extracted.get("city") or payload.get("city"), 100),
        "state":           _clean(extracted.get("state") or payload.get("state"), 100),
        "country":         _clean(extracted.get("country") or payload.get("country"), 100),
        "pincode_text":    _clean(extracted.get("pincode_text") or payload.get("zip_code"), 12),
        "company_name":    _clean(extracted.get("company_name") or payload.get("company_name"), 180),
        "ad_set":          _clean(payload.get("adset_name") or payload.get("ad_set_name"), 160),
        "ad":              _clean(payload.get("ad_name"), 160),
        "campaign_id":     payload.get("campaign_id"),
        "utm_source":      "facebook",
        "utm_medium":      "lead_ads",
        "utm_campaign":    _clean(payload.get("campaign_name"), 160),
        "consent":         bool(payload.get("consent", False)),
        "metadata":        {"fb_raw": payload},
    }


def normalize_google(payload: dict) -> dict:
    """
    Google Ads Lead Form Extension webhook.
    Ref: developers.google.com/google-ads/api/docs/leads/overview
    """
    user_column_data = payload.get("user_column_data") or []
    extracted: dict = {}
    for col in user_column_data:
        col_id = (col.get("column_id") or "").lower()
        val    = _clean(col.get("string_value") or col.get("value") or "")
        if "name" in col_id:
            extracted["name"] = val
        elif "phone" in col_id or "mobile" in col_id:
            extracted["mobile"] = _clean_mobile(val)
        elif "email" in col_id:
            extracted["email"] = val.lower()
        elif "city" in col_id:
            extracted["city"] = val
        elif "company" in col_id:
            extracted["company_name"] = val

    return {
        "source":          "google_lead_form",
        "source_platform": "Google Ads Lead Form",
        "external_id":     _clean(payload.get("lead_id") or payload.get("google_lead_id"), 160),
        "name":            extracted.get("name") or _clean(payload.get("name"), 160),
        "mobile":          extracted.get("mobile") or _clean_mobile(payload.get("phone")),
        "email":           extracted.get("email") or _clean(payload.get("email"), 254).lower(),
        "city":            extracted.get("city") or _clean(payload.get("city"), 100),
        "company_name":    extracted.get("company_name") or _clean(payload.get("company"), 180),
        "keyword":         _clean(payload.get("keyword"), 160),
        "utm_source":      "google",
        "utm_medium":      "cpc",
        "utm_campaign":    _clean(payload.get("campaign_name") or payload.get("campaign"), 160),
        "utm_term":        _clean(payload.get("keyword"), 160),
        "campaign_id":     payload.get("campaign_id"),
        "metadata":        {"google_raw": payload},
    }


def normalize_whatsapp(payload: dict) -> dict:
    """
    WhatsApp Cloud API / gateway inbound message lead.
    """
    contact    = payload.get("contact") or {}
    profile    = contact.get("profile") or {}
    wa_id      = _clean_mobile(payload.get("wa_id") or contact.get("wa_id") or payload.get("from"))
    name       = _clean(profile.get("name") or payload.get("name") or contact.get("name"), 160)
    source     = "whatsapp_click" if payload.get("referral") else "whatsapp"

    return {
        "source":           source,
        "source_platform":  "WhatsApp Business API",
        "whatsapp_number":  wa_id,
        "mobile":           wa_id,
        "name":             name,
        "email":            _clean(payload.get("email"), 254).lower(),
        "external_id":      _clean(payload.get("message_id") or payload.get("id"), 160),
        "utm_source":       "whatsapp",
        "utm_medium":       "messaging",
        "campaign_id":      payload.get("campaign_id"),
        "metadata":         {"wa_raw": {k: v for k, v in payload.items() if k not in ("message", "text")}},
    }


def normalize_form(payload: dict, source: str = "contact_form") -> dict:
    """
    Generic website / landing page / registration form POST.
    Supports standard HTML form field names + UTM params.
    """
    name = (
        _clean(payload.get("name") or payload.get("full_name"), 160)
        or f"{_clean(payload.get('first_name'))} {_clean(payload.get('last_name'))}".strip()
    )
    return {
        "source":           source,
        "source_platform":  "Website Form",
        "name":             name,
        "mobile":           _clean_mobile(payload.get("mobile") or payload.get("phone") or payload.get("phone_number")),
        "email":            _clean(payload.get("email"), 254).lower(),
        "company_name":     _clean(payload.get("company_name") or payload.get("company") or payload.get("business_name"), 180),
        "city":             _clean(payload.get("city"), 100),
        "state":            _clean(payload.get("state"), 100),
        "country":          _clean(payload.get("country"), 100),
        "pincode_text":     _clean(payload.get("pincode") or payload.get("zip_code"), 12),
        "landing_page":     _clean(payload.get("landing_page") or payload.get("page_url") or payload.get("referer"), 200),
        "utm_source":       _clean(payload.get("utm_source"), 160),
        "utm_medium":       _clean(payload.get("utm_medium"), 160),
        "utm_campaign":     _clean(payload.get("utm_campaign"), 160),
        "utm_term":         _clean(payload.get("utm_term"), 160),
        "utm_content":      _clean(payload.get("utm_content"), 160),
        "campaign_id":      payload.get("campaign_id"),
        "consent":          bool(payload.get("consent", False)),
        "tags":             payload.get("tags") if isinstance(payload.get("tags"), list) else [],
        "metadata":         {"form_raw": {k: v for k, v in payload.items() if "password" not in k.lower()}},
    }


def normalize_registration(payload: dict) -> dict:
    """User registration event (accounts.signals or registration view)."""
    result = normalize_form(payload, source="registration")
    result["source_platform"] = "Registration"
    result["consent"] = True  # Registering = explicit consent
    return result


def normalize_instagram_dm(payload: dict) -> dict:
    """Instagram DM inbound lead."""
    return {
        "source":          "instagram_dm",
        "source_platform": "Instagram DM",
        "external_id":     _clean(payload.get("sender_id") or payload.get("id"), 160),
        "name":            _clean(payload.get("name") or payload.get("username"), 160),
        "mobile":          _clean_mobile(payload.get("mobile") or payload.get("phone")),
        "email":           _clean(payload.get("email"), 254).lower(),
        "utm_source":      "instagram",
        "utm_medium":      "dm",
        "campaign_id":     payload.get("campaign_id"),
        "metadata":        {"ig_raw": payload},
    }


def normalize_messenger(payload: dict) -> dict:
    """Facebook Messenger lead."""
    sender = payload.get("sender") or {}
    return {
        "source":          "messenger",
        "source_platform": "Facebook Messenger",
        "external_id":     _clean(sender.get("id") or payload.get("sender_id"), 160),
        "name":            _clean(payload.get("name") or sender.get("name"), 160),
        "mobile":          _clean_mobile(payload.get("mobile") or payload.get("phone")),
        "email":           _clean(payload.get("email"), 254).lower(),
        "utm_source":      "facebook",
        "utm_medium":      "messenger",
        "campaign_id":     payload.get("campaign_id"),
        "metadata":        {"messenger_raw": payload},
    }


def normalize_linkedin(payload: dict) -> dict:
    """LinkedIn Lead Gen Form submission."""
    return {
        "source":          "linkedin",
        "source_platform": "LinkedIn Lead Gen Form",
        "external_id":     _clean(payload.get("lead_id") or payload.get("id"), 160),
        "name":            _clean(payload.get("firstName", "") + " " + payload.get("lastName", ""), 160).strip()
                           or _clean(payload.get("name"), 160),
        "mobile":          _clean_mobile(payload.get("phoneNumbers", [None])[0] if isinstance(payload.get("phoneNumbers"), list) else payload.get("mobile")),
        "email":           _clean(payload.get("emailAddress") or payload.get("email"), 254).lower(),
        "company_name":    _clean(payload.get("company") or payload.get("companyName"), 180),
        "utm_source":      "linkedin",
        "utm_medium":      "lead_gen",
        "utm_campaign":    _clean(payload.get("campaign_name"), 160),
        "campaign_id":     payload.get("campaign_id"),
        "metadata":        {"linkedin_raw": payload},
    }


def normalize_youtube(payload: dict) -> dict:
    """YouTube CTA / lead capture."""
    return {
        "source":          "youtube",
        "source_platform": "YouTube",
        "name":            _clean(payload.get("name") or payload.get("channel_name"), 160),
        "mobile":          _clean_mobile(payload.get("mobile") or payload.get("phone")),
        "email":           _clean(payload.get("email"), 254).lower(),
        "utm_source":      "youtube",
        "utm_medium":      "video",
        "utm_campaign":    _clean(payload.get("utm_campaign"), 160),
        "campaign_id":     payload.get("campaign_id"),
        "metadata":        {"yt_raw": payload},
    }


def normalize_chatbot(payload: dict) -> dict:
    """Chatbot session lead (khataapp chatbot or 3rd-party)."""
    return {
        "source":          "chatbot",
        "source_platform": "Chatbot",
        "name":            _clean(payload.get("name") or payload.get("user_name"), 160),
        "mobile":          _clean_mobile(payload.get("mobile") or payload.get("phone") or payload.get("wa_id")),
        "whatsapp_number": _clean_mobile(payload.get("wa_id") or payload.get("whatsapp")),
        "email":           _clean(payload.get("email"), 254).lower(),
        "city":            _clean(payload.get("city"), 100),
        "external_id":     _clean(payload.get("session_id") or payload.get("conversation_id"), 160),
        "utm_source":      payload.get("utm_source") or "chatbot",
        "utm_medium":      payload.get("utm_medium") or "bot",
        "campaign_id":     payload.get("campaign_id"),
        "tags":            payload.get("intent_tags") if isinstance(payload.get("intent_tags"), list) else [],
        "metadata":        {"bot_session": payload.get("session_data") or {}, "bot_intent": payload.get("intent")},
    }


def normalize_ai_agent(payload: dict) -> dict:
    """AI Agent captured lead."""
    result = normalize_chatbot(payload)
    result["source"] = "ai_agent"
    result["source_platform"] = "AI Agent"
    return result


def normalize_csv_row(row: dict) -> dict:
    """
    Single CSV row dict (from csv.DictReader or pandas).
    Accepts common column name variants (case-insensitive).
    """
    def get(*keys):
        for k in keys:
            for rk, rv in row.items():
                if rk.strip().lower() == k.lower():
                    return _clean(rv)
        return ""

    return {
        "source":        "csv_import",
        "source_platform": "CSV Import",
        "name":          get("name", "full_name", "customer_name", "lead_name"),
        "mobile":        _clean_mobile(get("mobile", "phone", "phone_number", "contact")),
        "whatsapp_number": _clean_mobile(get("whatsapp", "wa_number", "whatsapp_number")),
        "email":         get("email", "email_address").lower(),
        "company_name":  get("company", "company_name", "business_name", "firm_name"),
        "city":          get("city"),
        "state":         get("state"),
        "country":       get("country"),
        "pincode_text":  get("pincode", "zip", "zip_code", "postal_code"),
        "utm_source":    get("utm_source"),
        "utm_medium":    get("utm_medium"),
        "utm_campaign":  get("utm_campaign"),
        "tags":          [t.strip() for t in get("tags").split(",") if t.strip()] if get("tags") else [],
        "consent":       get("consent", "consent_given").lower() in ("yes", "true", "1", "y"),
        "assigned_team": get("team", "assigned_team", "sales_team"),
        "metadata":      {"csv_row": dict(row)},
    }


def normalize_generic(source: str, payload: dict) -> dict:
    """
    Passthrough normalizer for: manual, api, webhook, referral, qr, phone, sms.
    Accepts standard field names + UTM params.
    """
    result = normalize_form(payload, source=source)
    result["source"] = source
    result["source_platform"] = source.replace("_", " ").title()
    return result
