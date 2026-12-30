"""Reference-only Studio/Video content adapters for the existing Messaging Hub.

This module does not copy media, create campaigns, contact providers, or debit
any wallet.  It normalises existing Studio records into local draft previews.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from .services import validate_rich_payload


PLACEHOLDER_RE = re.compile(r"{{\s*([A-Za-z_][A-Za-z0-9_]*)\s*}}")


@dataclass(frozen=True)
class CompatibilityResult:
    status: str
    reasons: tuple[str, ...]
    content: dict

    def as_dict(self):
        return asdict(self)


def _text_from_config(config: dict | None, fallback: str = "") -> str:
    config = config or {}
    return str(config.get("text") or config.get("message") or config.get("caption") or fallback or "").strip()


def _safe_url(value: str | None) -> str:
    value = str(value or "").strip()
    return value if value.startswith("https://") else ""


def convert_for_channel(*, channel: str, title: str, config: dict | None = None, media_url: str = "", fallback_text: str = "") -> CompatibilityResult:
    """Create a local draft-only channel representation and explain limits."""
    text = _text_from_config(config, fallback_text)
    variables = sorted(set(PLACEHOLDER_RE.findall(text)))
    media_url = _safe_url(media_url or (config or {}).get("media") or (config or {}).get("media_url"))
    if channel == "sms":
        encoding = "GSM-7" if all(ord(char) < 128 for char in text) else "Unicode"
        unit = 160 if encoding == "GSM-7" else 70
        segments = max(1, (len(text) + unit - 1) // unit) if text else 0
        reasons = []
        if media_url:
            reasons.append("SMS cannot attach Studio image or video media; use approved text/link content instead.")
        if not text:
            reasons.append("SMS needs text content.")
        return CompatibilityResult("compatible_with_modifications" if reasons else "compatible", tuple(reasons), {"channel": "sms", "title": title, "text": text, "variables": variables, "character_count": len(text), "segment_estimate": segments, "encoding": encoding, "media_supported": False})
    if channel == "rcs":
        payload = dict(config or {})
        payload.setdefault("type", "media" if media_url and not text else "text")
        if text:
            payload.setdefault("text", text)
        if media_url:
            payload.setdefault("media", media_url)
        try:
            validate_rich_payload(payload)
        except Exception as exc:
            return CompatibilityResult("unsupported", (str(exc),), {"channel": "rcs", "title": title, "payload": payload, "variables": variables, "provider_capability": "not verified"})
        return CompatibilityResult("compatible_with_modifications", ("Local draft is valid. Provider capability, brand/agent launch and consent are required before dispatch.",), {"channel": "rcs", "title": title, "payload": payload, "variables": variables, "provider_capability": "not verified"})
    if channel == "whatsapp":
        content = {"channel": "whatsapp", "title": title, "header": str((config or {}).get("header") or ""), "body": text, "footer": str((config or {}).get("footer") or ""), "buttons": (config or {}).get("buttons", []), "media_url": media_url, "variables": variables}
        return CompatibilityResult("provider_approval_required", ("This is a local content draft. Official WhatsApp template/provider approval is required before a business-initiated send.",), content)
    return CompatibilityResult("unsupported", ("Unknown messaging channel.",), {"channel": channel, "title": title})
