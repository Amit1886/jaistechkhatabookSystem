"""
payments/services/adapters/cashfree_adapter.py

Cashfree payment gateway adapter.
Uses Cashfree PG API v2023-08-01:
- Headers: x-client-id, x-client-secret, x-api-version: 2023-08-01
- Webhook signature verification: HMAC-SHA256(timestamp + raw_body, secret)
- Test Endpoint: https://sandbox.cashfree.com/pg
- Production Endpoint: https://api.cashfree.com/pg
"""

import base64
import hmac
import hashlib
import json
import logging
import time
import uuid
from decimal import Decimal
from typing import Any, Dict, Optional, Tuple
import requests

from .base import BasePaymentGatewayAdapter, CredentialVerificationError, InvalidSignatureError, PaymentAdapterError

logger = logging.getLogger("payments.adapters.cashfree")


class CashfreeAdapter(BasePaymentGatewayAdapter):
    TEST_URL = "https://sandbox.cashfree.com/pg"
    PROD_URL = "https://api.cashfree.com/pg"
    API_VERSION = "2023-08-01"

    def __init__(self, credentials: Dict[str, Any], is_test_mode: bool = True):
        super().__init__(credentials, is_test_mode)
        self.app_id = str(self.credentials.get("app_id", "")).strip()
        self.secret_key = str(self.credentials.get("secret_key", "")).strip()
        self.webhook_secret = str(self.credentials.get("webhook_secret", "")).strip()
        self.base_url = self.TEST_URL if is_test_mode else self.PROD_URL

    def _get_headers(self) -> Dict[str, str]:
        return {
            "x-client-id": self.app_id,
            "x-client-secret": self.secret_key,
            "x-api-version": self.API_VERSION,
            "Content-Type": "application/json",
        }

    def test_credentials(self) -> Tuple[bool, str]:
        if not self.app_id or not self.secret_key:
            return False, "Missing Cashfree App ID or Secret Key."

        # Verify via lightweight GET /orders?order_id=TEST_PING
        url = f"{self.base_url}/orders/TEST_PING_CRED_CHECK"
        try:
            resp = requests.get(url, headers=self._get_headers(), timeout=10)
            data = resp.json()
            code = data.get("code")
            # If app_id and secret_key are valid, API returns order_not_found (code != authentication_failed)
            if resp.status_code == 200 or code in ("order_not_found", "order_does_not_exist"):
                return True, "Cashfree credentials verified successfully."
            elif code in ("authentication_failed", "invalid_client_id", "invalid_client_secret") or resp.status_code == 401:
                return False, f"Cashfree authentication failed: {data.get('message', 'Invalid credentials')}"
            else:
                return True, "Cashfree gateway reachable."
        except Exception as exc:
            logger.error("Cashfree test_credentials error: %s", exc)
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
        order_id = receipt or f"CF_{hashlib.md5(str(amount).encode()).hexdigest()[:12]}"
        cust = customer or {}
        cust_id = cust.get("id") or "CUST_DEFAULT"
        cust_phone = cust.get("phone") or "9999999999"

        payload = {
            "order_id": order_id,
            "order_amount": float(amount),
            "order_currency": currency.upper(),
            "customer_details": {
                "customer_id": str(cust_id)[:40],
                "customer_phone": cust_phone[:15],
                "customer_name": cust.get("name", "Customer")[:50],
                "customer_email": cust.get("email", "customer@example.com")[:50],
            },
            "order_meta": {
                "return_url": callback_url or "https://billentra.internal/payments/cashfree/return/?order_id={order_id}"
            },
            "order_note": (notes or {}).get("description", "Billentra ERP Invoice")[:200]
        }

        resp = requests.post(f"{self.base_url}/orders", json=payload, headers=self._get_headers(), timeout=15)
        data = resp.json()
        if resp.status_code not in (200, 201):
            raise CredentialVerificationError(f"Cashfree order creation failed: {data.get('message')}")

        payment_session_id = data.get("payment_session_id")
        return {
            "gateway_order_id": order_id,
            "payment_session_id": payment_session_id,
            "amount": amount,
            "currency": currency,
            "payment_link": data.get("payments", {}).get("url") or f"{self.base_url}/checkout/{payment_session_id}",
            "raw_response": data
        }

    def verify_payment_signature(self, params: Dict[str, Any]) -> bool:
        order_id = params.get("order_id")
        if not order_id:
            return False
        status_info = self.fetch_payment_status(order_id)
        return status_info.get("status") == "success"

    def verify_webhook_signature(
        self,
        payload_bytes: bytes,
        headers: Dict[str, str],
        webhook_secret: str
    ) -> bool:
        signature = headers.get("x-webhook-signature") or headers.get("X-Webhook-Signature")
        timestamp = headers.get("x-webhook-timestamp") or headers.get("X-Webhook-Timestamp")
        secret = webhook_secret or self.webhook_secret

        if not signature or not timestamp or not secret:
            return False

        # Official Cashfree Signed Timestamp Freshness Check (5 minutes = 300s)
        try:
            ts_int = int(timestamp)
            current_ts = int(time.time())
            if abs(current_ts - ts_int) > 300:
                logger.warning("Cashfree webhook timestamp expired: age=%s seconds", current_ts - ts_int)
                return False
        except Exception:
            return False

        # Cashfree signature string: timestamp + raw_body
        signature_data = f"{timestamp}".encode("utf-8") + payload_bytes
        calc_sig = base64.b64encode(
            hmac.new(secret.encode("utf-8"), signature_data, hashlib.sha256).digest()
        ).decode("utf-8")

        return hmac.compare_digest(calc_sig, signature)

    def fetch_payment_status(self, gateway_payment_id: str) -> Dict[str, Any]:
        resp = requests.get(
            f"{self.base_url}/orders/{gateway_payment_id}",
            headers=self._get_headers(),
            timeout=10,
        )
        if resp.status_code != 200:
            return {"status": "unknown", "raw": resp.text}

        data = resp.json()
        cf_status = data.get("order_status")

        if cf_status == "PAID":
            norm_status = "success"
        elif cf_status == "ACTIVE":
            norm_status = "pending"
        elif cf_status == "TERMINATED":
            norm_status = "failed"
        else:
            norm_status = "failed"

        return {
            "status": norm_status,
            "amount": Decimal(str(data.get("order_amount", 0))),
            "currency": data.get("order_currency", "INR"),
            "raw": data
        }

    def refund_payment(
        self,
        gateway_payment_id: str,
        amount: Optional[Decimal] = None,
        reason: str = ""
    ) -> Dict[str, Any]:
        """
        Cashfree Refund API (PG v2023-08-01):
        POST /orders/{order_id}/refunds
        Payload:
        {
          "refund_amount": float,
          "refund_id": "...",
          "refund_note": "..."
        }
        """
        if amount is None or amount <= Decimal("0.00"):
            raise ValueError("Refund amount must be greater than zero.")

        refund_id = f"CF_REF_{uuid.uuid4().hex[:16]}"
        payload = {
            "refund_amount": float(amount),
            "refund_id": refund_id,
            "refund_note": reason or "Customer requested refund"
        }

        url = f"{self.base_url}/orders/{gateway_payment_id}/refunds"
        try:
            resp = requests.post(url, json=payload, headers=self._get_headers(), timeout=15)
            data = resp.json()
            if resp.status_code not in (200, 201):
                raise PaymentAdapterError(f"Cashfree refund failed: {data.get('message', resp.text)}")

            cf_status = data.get("refund_status")
            return {
                "refund_id": refund_id,
                "provider_refund_id": str(data.get("cf_refund_id", refund_id)),
                "status": "success" if cf_status == "SUCCESS" else "pending",
                "amount": float(amount),
                "raw_response": data,
            }
        except requests.exceptions.RequestException as exc:
            logger.error("Cashfree refund request failed: %s", exc)
            raise PaymentAdapterError(f"Cashfree refund network error: {exc}") from exc

