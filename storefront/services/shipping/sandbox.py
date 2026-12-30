"""Safe, read-only Shiprocket sandbox serviceability support."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
from urllib.parse import urlparse

import requests
from django.conf import settings
from django.core.cache import cache


PRODUCTION_HOSTS = frozenset({"apiv2.shiprocket.in", "api.shiprocket.in"})


def _allowed_hosts() -> set[str]:
    return {host.strip().lower() for host in str(getattr(settings, "SHIPROCKET_SANDBOX_ALLOWED_HOSTS", "") or "").split(",") if host.strip()}


def validate_sandbox_config(config: dict) -> tuple[dict, str | None]:
    if not bool((config or {}).get("sandbox_mode")):
        return {}, "Sandbox mode is disabled for this shipping provider."
    base = str((config or {}).get("sandbox_api_base") or "").strip().rstrip("/")
    parsed = urlparse(base)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not host or parsed.path not in {"", "/"}:
        return {}, "Configure a valid HTTPS sandbox API base URL."
    if host in PRODUCTION_HOSTS or host.endswith(".shiprocket.in") and host == "apiv2.shiprocket.in":
        return {}, "Production Shiprocket hosts are not permitted in sandbox mode."
    if host not in _allowed_hosts():
        return {}, "Sandbox host is not approved by server configuration."
    email = str((config or {}).get("email") or "").strip()
    password = str((config or {}).get("password") or "").strip()
    if not email or not password:
        return {}, "Sandbox API-user credentials are not configured."
    return {"base": base, "email": email, "password": password}, None


def _validate_inputs(data: dict) -> tuple[dict, str | None]:
    pickup, delivery = str(data.get("pickup_postcode") or "").strip(), str(data.get("delivery_postcode") or "").strip()
    if not (pickup.isdigit() and delivery.isdigit() and len(pickup) == len(delivery) == 6):
        return {}, "Pickup and delivery postcodes must each be six digits."
    try:
        weight = Decimal(str(data.get("weight") or ""))
    except (InvalidOperation, ValueError):
        return {}, "Weight must be a positive number in kilograms."
    if weight <= 0 or weight > Decimal("50"):
        return {}, "Weight must be greater than zero and no more than 50 kg."
    cod = str(data.get("cod") or "").strip()
    if cod not in {"0", "1"}:
        return {}, "COD must be 0 or 1."
    return {"pickup_postcode": pickup, "delivery_postcode": delivery, "weight": str(weight), "cod": cod}, None


def _safe_couriers(body: object) -> list[dict]:
    source = body if isinstance(body, dict) else {}
    rows = source.get("available_courier_companies") or (source.get("data") or {}).get("available_courier_companies") or []
    if not isinstance(rows, list):
        return []
    return [{key: row.get(key) for key in ("courier_company_id", "courier_name", "rate", "freight_charge", "estimated_delivery_days", "etd", "cod") if key in row} for row in rows if isinstance(row, dict)]


def check_serviceability(*, config: dict, data: dict) -> tuple[dict, int]:
    credentials, error = validate_sandbox_config(config)
    if error:
        return {"ok": False, "code": "sandbox_not_configured", "message": error}, 409
    params, error = _validate_inputs(data)
    if error:
        return {"ok": False, "code": "invalid_request", "message": error}, 400
    cache_key = "shiprocket-sandbox-token:" + credentials["base"] + ":" + credentials["email"].lower()
    token = cache.get(cache_key)
    try:
        if not token:
            login = requests.post(credentials["base"] + "/v1/external/auth/login", json={"email": credentials["email"], "password": credentials["password"]}, timeout=(4, 12))
            print("Shiprocket sandbox login status:", login.status_code)
            print("Shiprocket sandbox login response:", login.text[:500])
            if not login.ok:
                # Provider status is useful for remediation, but its response
                # body can contain account details and must never reach UI.
                if login.status_code == 401:
                    message = "Sandbox API-user email or password was rejected. Save newly rotated API-user credentials and try again."
                elif login.status_code == 498:
                    message = ("Sandbox login returned HTTP 498. Confirm the sandbox API-user ""credentials and authentication endpoint with Shiprocket.")   
                elif login.status_code == 403:
                    message = "Sandbox API user is not permitted for this account. Confirm sandbox API access with Shiprocket."
                elif login.status_code == 429:
                    message = "Sandbox authentication is temporarily rate-limited. Wait before retrying."
                elif login.status_code == 404:
                    message = "Sandbox authentication endpoint was not found. Confirm the provider-issued sandbox base URL."
                elif login.status_code in {400, 422}:
                    message = "Sandbox authentication request was rejected as invalid. Confirm this is an API-user email/password for the selected sandbox account."
                elif login.status_code >= 500:
                    message = "Shiprocket sandbox authentication is temporarily unavailable. Retry later; no shipment was created."
                else:
                    message = f"Sandbox authentication was rejected by the provider (HTTP {login.status_code})."
                return {"ok": False, "code": "authentication_failed", "message": message}, 502
            try:
                token = login.json().get("token")
            except (ValueError, AttributeError):
                token = None
            if not isinstance(token, str) or not token.strip():
                return {"ok": False, "code": "authentication_failed", "message": "Sandbox authentication returned no usable token."}, 502
            cache.set(cache_key, token, timeout=60 * 15)
        response = requests.get(
            credentials["base"] + "/v1/external/courier/serviceability",
            params=params,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/json",
           },
           timeout=(4, 12),
        )
        if not response.ok:
            if response.status_code in {401, 498}:
                cache.delete(cache_key)
                return {
                    "ok": False,
                    "code": "invalid_token",
                    "message": (
                        "Sandbox token was rejected. Cached token cleared; "
                        "retry the serviceability check to request a fresh token."
                    ),
                }, 502

            return {
                "ok": False,
                "code": "provider_error",
                "message": (
                    f"Sandbox serviceability request failed "
                    f"(HTTP {response.status_code})."
                ),
            }, 502
        try:
            body = response.json()
        except ValueError:
            return {"ok": False, "code": "invalid_provider_response", "message": "Sandbox returned an invalid response."}, 502
        couriers = _safe_couriers(body)
        return {"ok": True, "mode": "sandbox", "verified": True, "couriers": couriers, "empty": not bool(couriers)}, 200
    except requests.exceptions.Timeout:
        return {"ok": False, "code": "timeout", "message": "Sandbox request timed out."}, 504
    except requests.exceptions.SSLError:
        return {"ok": False, "code": "tls_error", "message": "Sandbox TLS verification failed."}, 502
    except requests.exceptions.ConnectionError:
        return {"ok": False, "code": "network_error", "message": "Sandbox host could not be reached."}, 502
    except requests.exceptions.RequestException:
        return {"ok": False, "code": "provider_error", "message": "Sandbox request could not be completed."}, 502
