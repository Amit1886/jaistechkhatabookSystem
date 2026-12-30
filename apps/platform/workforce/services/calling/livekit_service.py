import base64
import hashlib
import hmac
import json
import os
import time
from django.conf import settings


def get_calling_provider() -> str:
    provider = (getattr(settings, "CALLING_PROVIDER", None) or os.environ.get("CALLING_PROVIDER") or "mesh").strip().lower()
    if provider == "livekit" and is_livekit_configured():
        return "livekit"
    return "mesh"


def is_livekit_configured() -> bool:
    url = getattr(settings, "LIVEKIT_URL", None) or os.environ.get("LIVEKIT_URL", "")
    key = getattr(settings, "LIVEKIT_API_KEY", None) or os.environ.get("LIVEKIT_API_KEY", "")
    secret = getattr(settings, "LIVEKIT_API_SECRET", None) or os.environ.get("LIVEKIT_API_SECRET", "")
    return bool(url and key and secret)


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def generate_livekit_token(user, room_name: str, ttl_seconds: int = 300) -> str:
    api_key = getattr(settings, "LIVEKIT_API_KEY", None) or os.environ.get("LIVEKIT_API_KEY", "")
    api_secret = getattr(settings, "LIVEKIT_API_SECRET", None) or os.environ.get("LIVEKIT_API_SECRET", "")
    if not api_key or not api_secret:
        raise ValueError("LiveKit credentials are not configured.")

    now = int(time.time())
    header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8"))
    payload = _b64url(json.dumps({
        "iss": api_key,
        "sub": str(user.id),
        "name": user.get_full_name() or user.username,
        "nbf": now,
        "exp": now + ttl_seconds,
        "video": {"room": room_name, "roomJoin": True, "canPublish": True, "canSubscribe": True},
    }, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = _b64url(hmac.new(api_secret.encode("utf-8"), signing_input, hashlib.sha256).digest())
    return f"{header}.{payload}.{sig}"


def get_room_name(tenant, channel) -> str:
    return f"billentra_{tenant.id}_{channel.id}"
