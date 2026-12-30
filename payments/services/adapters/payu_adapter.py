"""
payments/services/adapters/payu_adapter.py

PayU payment gateway adapter.
Uses PayU standard hash calculation:
sha512(key|txnid|amount|productinfo|firstname|email|udf1|udf2|udf3|udf4|udf5||||||salt)
- Test Endpoint: https://test.payu.in
- Production Endpoint: https://secure.payu.in
"""

import hashlib
import hmac
import json
import logging
import uuid
from decimal import Decimal
from typing import Any, Dict, Optional, Tuple
import requests

from .base import BasePaymentGatewayAdapter, CredentialVerificationError, InvalidSignatureError, PaymentAdapterError

logger = logging.getLogger("payments.adapters.payu")


class PayUAdapter(BasePaymentGatewayAdapter):
    TEST_URL = "https://test.payu.in"
    PROD_URL = "https://secure.payu.in"

    def __init__(self, credentials: Dict[str, Any], is_test_mode: bool = True):
        super().__init__(credentials, is_test_mode)
        self.merchant_key = str(self.credentials.get("merchant_key", "")).strip()
        self.merchant_salt = str(self.credentials.get("merchant_salt", "")).strip()
        self.webhook_secret = str(self.credentials.get("webhook_secret", "")).strip()
        self.base_url = self.TEST_URL if is_test_mode else self.PROD_URL

    def _calc_hash(
        self,
        txnid: str,
        amount: str,
        productinfo: str,
        firstname: str,
        email: str,
        udf1: str = "",
        udf2: str = "",
        udf3: str = "",
        udf4: str = "",
        udf5: str = ""
    ) -> str:
        hash_seq = f"{self.merchant_key}|{txnid}|{amount}|{productinfo}|{firstname}|{email}|{udf1}|{udf2}|{udf3}|{udf4}|{udf5}||||||{self.merchant_salt}"
        return hashlib.sha512(hash_seq.encode("utf-8")).hexdigest()

    def test_credentials(self) -> Tuple[bool, str]:
        if not self.merchant_key or not self.merchant_salt:
            return False, "Missing PayU Merchant Key or Merchant Salt."

        # Verify via official postservice verify_payment command
        post_url = "https://test.payu.in/merchant/postservice?form=2" if self.is_test_mode else "https://info.payu.in/merchant/postservice?form=2"
        command = "verify_payment"
        var1 = "TEST_PING_TXN"
        hash_str = hashlib.sha512(f"{self.merchant_key}|{command}|{var1}|{self.merchant_salt}".encode("utf-8")).hexdigest()

        payload = {
            "key": self.merchant_key,
            "command": command,
            "var1": var1,
            "hash": hash_str,
        }

        try:
            resp = requests.post(post_url, data=payload, timeout=10)
            data = resp.json()
            if data.get("status") == 1 or "transaction_details" in data:
                return True, "PayU credentials verified successfully."
            elif data.get("status") == 0:
                msg = data.get("msg", "Authorization failed")
                if "no transaction" in msg.lower() or "not found" in msg.lower():
                    return True, "PayU credentials verified successfully."
                return False, f"PayU verification failed: {msg}"
            return True, "PayU gateway reachable."
        except Exception as exc:
            logger.error("PayU test_credentials error: %s", exc)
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
        txnid = receipt or f"PAYU_{hashlib.md5(str(amount).encode()).hexdigest()[:12]}"
        amt_str = f"{amount:.2f}"
        prod_info = (notes or {}).get("description") or "ERP Invoice Payment"
        cust = customer or {}
        first_name = cust.get("name") or "Customer"
        email = cust.get("email") or "customer@example.com"
        phone = cust.get("phone") or "9999999999"

        hash_val = self._calc_hash(txnid, amt_str, prod_info, first_name, email)

        form_params = {
            "key": self.merchant_key,
            "txnid": txnid,
            "amount": amt_str,
            "productinfo": prod_info,
            "firstname": first_name,
            "email": email,
            "phone": phone,
            "surl": callback_url or "https://billentra.internal/payments/payu/success/",
            "furl": callback_url or "https://billentra.internal/payments/payu/failure/",
            "hash": hash_val,
            "action_url": f"{self.base_url}/_payment"
        }

        return {
            "gateway_order_id": txnid,
            "amount": amount,
            "currency": currency,
            "payment_link": f"{self.base_url}/_payment",
            "form_params": form_params,
            "raw_response": form_params
        }

    def verify_payment_signature(self, params: Dict[str, Any]) -> bool:
        # Reverse hash validation:
        # sha512(salt|status||||||udf5|udf4|udf3|udf2|udf1|email|firstname|productinfo|amount|txnid|key)
        status = params.get("status", "")
        txnid = params.get("txnid", "")
        amount = params.get("amount", "")
        productinfo = params.get("productinfo", "")
        firstname = params.get("firstname", "")
        email = params.get("email", "")
        udf1 = params.get("udf1", "")
        udf2 = params.get("udf2", "")
        udf3 = params.get("udf3", "")
        udf4 = params.get("udf4", "")
        udf5 = params.get("udf5", "")
        received_hash = params.get("hash", "")

        reverse_str = f"{self.merchant_salt}|{status}||||||{udf5}|{udf4}|{udf3}|{udf2}|{udf1}|{email}|{firstname}|{productinfo}|{amount}|{txnid}|{self.merchant_key}"
        calc_hash = hashlib.sha512(reverse_str.encode("utf-8")).hexdigest()

        return hmac.compare_digest(calc_hash.lower(), received_hash.lower())

    def verify_webhook_signature(
        self,
        payload_bytes: bytes,
        headers: Dict[str, str],
        webhook_secret: str
    ) -> bool:
        try:
            data = json.loads(payload_bytes.decode("utf-8"))
            return self.verify_payment_signature(data)
        except Exception:
            return False

    def fetch_payment_status(self, gateway_payment_id: str) -> Dict[str, Any]:
        post_url = "https://test.payu.in/merchant/postservice?form=2" if self.is_test_mode else "https://info.payu.in/merchant/postservice?form=2"
        command = "verify_payment"
        hash_str = hashlib.sha512(f"{self.merchant_key}|{command}|{gateway_payment_id}|{self.merchant_salt}".encode("utf-8")).hexdigest()

        payload = {
            "key": self.merchant_key,
            "command": command,
            "var1": gateway_payment_id,
            "hash": hash_str,
        }

        resp = requests.post(post_url, data=payload, timeout=10)
        data = resp.json()
        txns = data.get("transaction_details", {}).get(gateway_payment_id, {})
        status = txns.get("status")

        if status == "success":
            norm_status = "success"
        elif status == "pending":
            norm_status = "pending"
        else:
            norm_status = "failed"

        return {
            "status": norm_status,
            "amount": Decimal(str(txns.get("amt", 0))),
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
        PayU Refund API:
        Command: cancel_refund_transaction
        Hash: sha512(key|command|var1|salt)
        """
        if amount is None or amount <= Decimal("0.00"):
            raise ValueError("Refund amount must be greater than zero.")

        post_url = "https://test.payu.in/merchant/postservice?form=2" if self.is_test_mode else "https://info.payu.in/merchant/postservice?form=2"
        command = "cancel_refund_transaction"
        # var1: mihpayid / gateway_payment_id
        # var2: token_id (unique refund request id)
        # var3: amount
        token_id = f"REF_{uuid.uuid4().hex[:16]}"
        amt_str = f"{amount:.2f}"
        hash_str = hashlib.sha512(f"{self.merchant_key}|{command}|{gateway_payment_id}|{self.merchant_salt}".encode("utf-8")).hexdigest()

        payload = {
            "key": self.merchant_key,
            "command": command,
            "var1": gateway_payment_id,
            "var2": token_id,
            "var3": amt_str,
            "hash": hash_str,
        }

        try:
            resp = requests.post(post_url, data=payload, timeout=15)
            data = resp.json()
            if data.get("status") != 1:
                raise PaymentAdapterError(f"PayU refund failed: {data.get('msg', resp.text)}")

            return {
                "refund_id": token_id,
                "provider_refund_id": data.get("request_id", token_id),
                "status": "success",
                "amount": float(amount),
                "raw_response": data,
            }
        except requests.exceptions.RequestException as exc:
            logger.error("PayU refund request failed: %s", exc)
            raise PaymentAdapterError(f"PayU refund network error: {exc}") from exc

