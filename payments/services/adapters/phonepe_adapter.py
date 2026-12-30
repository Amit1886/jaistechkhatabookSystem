"""
payments/services/adapters/phonepe_adapter.py

PhonePe payment gateway adapter.
Uses PhonePe standard v1 API specifications:
- Payload base64 encoding
- Checksum: SHA256(base64Payload + apiEndpoint + saltKey) + "###" + saltIndex
- Test Endpoint: https://api-preprod.phonepe.com/apis/pg-sandbox
- Production Endpoint: https://api.phonepe.com/apis/hermes
"""

import base64
import hashlib
import hmac
import json
import logging
import uuid
from decimal import Decimal
from typing import Any, Dict, Optional, Tuple
import requests

from .base import BasePaymentGatewayAdapter, CredentialVerificationError, InvalidSignatureError, PaymentAdapterError

logger = logging.getLogger("payments.adapters.phonepe")


class PhonePeAdapter(BasePaymentGatewayAdapter):
    TEST_URL = "https://api-preprod.phonepe.com/apis/pg-sandbox"
    PROD_URL = "https://api.phonepe.com/apis/hermes"

    def __init__(self, credentials: Dict[str, Any], is_test_mode: bool = True):
        super().__init__(credentials, is_test_mode)
        self.merchant_id = str(self.credentials.get("merchant_id", "")).strip()
        self.salt_key = str(self.credentials.get("salt_key", "")).strip()
        self.salt_index = str(self.credentials.get("salt_index", "1")).strip()
        self.webhook_secret = str(self.credentials.get("webhook_secret", "")).strip()
        self.base_url = self.TEST_URL if is_test_mode else self.PROD_URL

    def _calc_checksum(self, base64_payload: str, endpoint: str) -> str:
        data = f"{base64_payload}{endpoint}{self.salt_key}"
        sha256_hash = hashlib.sha256(data.encode("utf-8")).hexdigest()
        return f"{sha256_hash}###{self.salt_index}"

    def test_credentials(self) -> Tuple[bool, str]:
        if not self.merchant_id or not self.salt_key:
            return False, "Missing PhonePe Merchant ID or Salt Key."

        # Non-financial check: verify status check endpoint for dummy transaction
        endpoint = f"/pg/v1/status/{self.merchant_id}/TEST_PING_TXN"
        checksum = self._calc_checksum("", endpoint)
        headers = {
            "Content-Type": "application/json",
            "X-VERIFY": checksum,
            "X-MERCHANT-ID": self.merchant_id,
        }

        try:
            resp = requests.get(f"{self.base_url}{endpoint}", headers=headers, timeout=10)
            data = resp.json()
            code = data.get("code")
            # If credentials are valid, API returns TRANSACTION_NOT_FOUND or SUCCESS (code != BAD_REQUEST / UNAUTHORIZED)
            if resp.status_code == 200 or code in ("TRANSACTION_NOT_FOUND", "PAYMENT_NOT_FOUND"):
                return True, "PhonePe credentials verified successfully."
            elif code in ("KEY_NOT_FOUND", "AUTHORIZATION_FAILED", "BAD_REQUEST"):
                msg = data.get("message", "Authorization failed")
                return False, f"PhonePe authorization failed: {msg}"
            else:
                return True, f"PhonePe API reachable (status code: {code})."
        except Exception as exc:
            logger.error("PhonePe test_credentials error: %s", exc)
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
        txn_id = (receipt or f"TXN_{hashlib.md5(str(amount).encode()).hexdigest()[:12]}")[:35]

        cust_id = (customer or {}).get("id") or "CUST_DEFAULT"
        req_payload = {
            "merchantId": self.merchant_id,
            "merchantTransactionId": txn_id,
            "merchantUserId": str(cust_id)[:30],
            "amount": amount_paise,
            "redirectUrl": callback_url or "https://billentra.internal/payments/callback/",
            "redirectMode": "POST",
            "callbackUrl": callback_url or "https://billentra.internal/payments/webhook/",
            "paymentInstrument": {
                "type": "PAY_PAGE"
            }
        }

        b64_payload = base64.b64encode(json.dumps(req_payload).encode("utf-8")).decode("utf-8")
        endpoint = "/pg/v1/pay"
        checksum = self._calc_checksum(b64_payload, endpoint)

        headers = {
            "Content-Type": "application/json",
            "X-VERIFY": checksum,
        }

        resp = requests.post(
            f"{self.base_url}{endpoint}",
            json={"request": b64_payload},
            headers=headers,
            timeout=15,
        )
        data = resp.json()
        if not data.get("success"):
            raise CredentialVerificationError(f"PhonePe order creation failed: {data.get('message')}")

        pay_url = data.get("data", {}).get("instrumentResponse", {}).get("redirectInfo", {}).get("url")
        return {
            "gateway_order_id": txn_id,
            "amount": amount,
            "currency": currency,
            "payment_link": pay_url,
            "raw_response": data
        }

    def verify_payment_signature(self, params: Dict[str, Any]) -> bool:
        # Browser return callback verification
        checksum = params.get("checksum") or params.get("X-VERIFY")
        b64_response = params.get("response", "")
        if not checksum or not b64_response:
            return False

        calculated = self._calc_checksum(b64_response, "")
        return hmac.compare_digest(calculated.split("###")[0], checksum.split("###")[0])

    def verify_webhook_signature(
        self,
        payload_bytes: bytes,
        headers: Dict[str, str],
        webhook_secret: str
    ) -> bool:
        x_verify = headers.get("X-VERIFY") or headers.get("x-verify")
        if not x_verify:
            return False

        try:
            raw_text = payload_bytes.decode("utf-8")
            data = json.loads(raw_text)
            b64_response = data.get("response", "")
        except Exception:
            b64_response = raw_text

        calculated = self._calc_checksum(b64_response, "")
        return hmac.compare_digest(calculated.split("###")[0], x_verify.split("###")[0])

    def fetch_payment_status(self, gateway_payment_id: str) -> Dict[str, Any]:
        endpoint = f"/pg/v1/status/{self.merchant_id}/{gateway_payment_id}"
        checksum = self._calc_checksum("", endpoint)
        headers = {
            "Content-Type": "application/json",
            "X-VERIFY": checksum,
            "X-MERCHANT-ID": self.merchant_id,
        }

        resp = requests.get(f"{self.base_url}{endpoint}", headers=headers, timeout=10)
        data = resp.json()
        code = data.get("code")

        if code == "PAYMENT_SUCCESS":
            norm_status = "success"
        elif code in ("PAYMENT_PENDING", "INTERNAL_SERVER_ERROR"):
            norm_status = "pending"
        else:
            norm_status = "failed"

        amount_val = Decimal(str(data.get("data", {}).get("amount", 0))) / Decimal("100")
        return {
            "status": norm_status,
            "amount": amount_val,
            "currency": "INR",
            "raw": data
        }

    def refund_payment(
        self,
        gateway_payment_id: str,
        amount: Optional[Decimal] = None,
        reason: str = ""
    ) -> Dict[str, Any]:
        """
        PhonePe PG v1 Refund API:
        POST /pg/v1/refund
        Payload base64 encoded:
        {
          "merchantId": "...",
          "merchantTransactionId": "REFUND_...",
          "originalTransactionId": gateway_payment_id,
          "amount": amount_in_paise,
          "callbackUrl": "..."
        }
        """
        if amount is None or amount <= Decimal("0.00"):
            raise ValueError("Refund amount must be greater than zero.")

        amount_paise = int(round(Decimal(str(amount)) * 100))
        refund_txn_id = f"REF_{uuid.uuid4().hex[:16]}"

        req_payload = {
            "merchantId": self.merchant_id,
            "merchantTransactionId": refund_txn_id,
            "originalTransactionId": gateway_payment_id,
            "amount": amount_paise,
            "callbackUrl": "https://billentra.internal/payments/phonepe/refund_callback/",
        }

        b64_payload = base64.b64encode(json.dumps(req_payload).encode("utf-8")).decode("utf-8")
        endpoint = "/pg/v1/refund"
        checksum = self._calc_checksum(b64_payload, endpoint)

        headers = {
            "Content-Type": "application/json",
            "X-VERIFY": checksum,
        }

        try:
            resp = requests.post(
                f"{self.base_url}{endpoint}",
                json={"request": b64_payload},
                headers=headers,
                timeout=15,
            )
            data = resp.json()
            if not data.get("success"):
                raise PaymentAdapterError(f"PhonePe refund failed: {data.get('message', resp.text)}")
            return {
                "refund_id": refund_txn_id,
                "provider_refund_id": data.get("data", {}).get("transactionId", refund_txn_id),
                "status": "success" if data.get("code") == "PAYMENT_SUCCESS" else "pending",
                "amount": float(amount),
                "raw_response": data,
            }
        except requests.exceptions.RequestException as exc:
            logger.error("PhonePe refund request failed: %s", exc)
            raise PaymentAdapterError(f"PhonePe refund network error: {exc}") from exc

