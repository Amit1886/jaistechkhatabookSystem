"""
payments/services/adapters/razorpay_adapter.py

Razorpay payment gateway adapter.
Uses official Razorpay API (HMAC-SHA256 signatures, /v1/orders, /v1/payments).
"""

import hmac
import hashlib
import json
import logging
from decimal import Decimal
from typing import Any, Dict, Optional, Tuple
import requests

from .base import BasePaymentGatewayAdapter, CredentialVerificationError, InvalidSignatureError

logger = logging.getLogger("payments.adapters.razorpay")


class RazorpayAdapter(BasePaymentGatewayAdapter):
    BASE_URL = "https://api.razorpay.com/v1"

    def __init__(self, credentials: Dict[str, Any], is_test_mode: bool = True):
        super().__init__(credentials, is_test_mode)
        self.key_id = str(self.credentials.get("key_id", "")).strip()
        self.key_secret = str(self.credentials.get("key_secret", "")).strip()
        self.webhook_secret = str(self.credentials.get("webhook_secret", "")).strip()

    def test_credentials(self) -> Tuple[bool, str]:
        """
        Verify credentials via GET /v1/payments?count=1 lightweight fetch.
        """
        if not self.key_id or not self.key_secret:
            return False, "Missing Razorpay Key ID or Key Secret."

        try:
            resp = requests.get(
                f"{self.BASE_URL}/payments",
                params={"count": 1},
                auth=(self.key_id, self.key_secret),
                timeout=10,
            )
            if resp.status_code == 200:
                return True, "Razorpay credentials verified successfully."
            elif resp.status_code == 401:
                return False, "Authentication failed: Invalid Key ID or Key Secret."
            else:
                err_msg = resp.json().get("error", {}).get("description", resp.text)
                return False, f"Razorpay verification returned HTTP {resp.status_code}: {err_msg}"
        except Exception as exc:
            logger.error("Razorpay test_credentials error: %s", exc)
            return False, f"Connection error: {exc}"

    def create_order(
        self,
        *,
        amount: Decimal,
        currency: str = "INR",
        receipt: str = "",
        customer: Optional[Dict[str, Any]] = None,
        notes: Optional[Dict[str, str]] = None,
        callback_url: Optional[str] = None
    ) -> Dict[str, Any]:
        amount_paise = int(round(Decimal(str(amount)) * 100))
        payload = {
            "amount": amount_paise,
            "currency": currency.upper(),
            "receipt": (receipt or "rcpt")[:40],
            "notes": notes or {},
            "payment_capture": 1
        }

        resp = requests.post(
            f"{self.BASE_URL}/orders",
            json=payload,
            auth=(self.key_id, self.key_secret),
            timeout=15,
        )
        if resp.status_code not in (200, 201):
            err_msg = resp.json().get("error", {}).get("description", resp.text)
            raise CredentialVerificationError(f"Razorpay order creation failed: {err_msg}")

        data = resp.json()
        return {
            "gateway_order_id": data.get("id"),
            "amount": amount,
            "currency": currency,
            "key_id": self.key_id,
            "raw_response": data
        }

    def verify_payment_signature(self, params: Dict[str, Any]) -> bool:
        """
        Verifies checkout return payload: razorpay_order_id|razorpay_payment_id
        """
        order_id = params.get("razorpay_order_id")
        payment_id = params.get("razorpay_payment_id")
        signature = params.get("razorpay_signature")

        if not (order_id and payment_id and signature):
            return False

        msg = f"{order_id}|{payment_id}".encode("utf-8")
        generated_signature = hmac.new(
            self.key_secret.encode("utf-8"),
            msg,
            hashlib.sha256
        ).hexdigest()

        return hmac.compare_digest(generated_signature, signature)

    def verify_webhook_signature(
        self,
        payload_bytes: bytes,
        headers: Dict[str, str],
        webhook_secret: str
    ) -> bool:
        signature = headers.get("X-Razorpay-Signature") or headers.get("x-razorpay-signature")
        secret = webhook_secret or self.webhook_secret
        if not signature or not secret:
            return False

        generated_signature = hmac.new(
            secret.encode("utf-8"),
            payload_bytes,
            hashlib.sha256
        ).hexdigest()

        return hmac.compare_digest(generated_signature, signature)

    def fetch_payment_status(self, gateway_payment_id: str) -> Dict[str, Any]:
        resp = requests.get(
            f"{self.BASE_URL}/payments/{gateway_payment_id}",
            auth=(self.key_id, self.key_secret),
            timeout=10,
        )
        if resp.status_code != 200:
            return {"status": "unknown", "raw": resp.text}

        data = resp.json()
        rzp_status = data.get("status")
        # Normalize status
        if rzp_status == "captured":
            norm_status = "success"
        elif rzp_status in ("authorized", "created"):
            norm_status = "pending"
        elif rzp_status == "refunded":
            norm_status = "refunded"
        else:
            norm_status = "failed"

        return {
            "status": norm_status,
            "amount": Decimal(str(data.get("amount", 0))) / Decimal("100"),
            "currency": data.get("currency", "INR"),
            "raw": data
        }

    def refund_payment(
        self,
        gateway_payment_id: str,
        amount: Optional[Decimal] = None,
        reason: str = ""
    ) -> Dict[str, Any]:
        payload = {}
        if amount is not None:
            payload["amount"] = int(round(Decimal(str(amount)) * 100))
        if reason:
            payload["notes"] = {"reason": reason[:200]}

        resp = requests.post(
            f"{self.BASE_URL}/payments/{gateway_payment_id}/refund",
            json=payload,
            auth=(self.key_id, self.key_secret),
            timeout=15,
        )
        if resp.status_code not in (200, 201):
            raise PaymentAdapterError(f"Razorpay refund failed: {resp.text}")
        return resp.json()

