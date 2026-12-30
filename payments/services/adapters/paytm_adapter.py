"""
payments/services/adapters/paytm_adapter.py

Paytm payment gateway adapter.
Uses Paytm All-In-One SDK and Initiate Transaction API.
- Test Endpoint: https://securegw-stage.paytm.in
- Production Endpoint: https://securegw.paytm.in
"""

import hashlib
import json
import logging
import uuid
from decimal import Decimal
from typing import Any, Dict, Optional, Tuple
import requests

from .base import BasePaymentGatewayAdapter, CredentialVerificationError, InvalidSignatureError, PaymentAdapterError

logger = logging.getLogger("payments.adapters.paytm")


class PaytmAdapter(BasePaymentGatewayAdapter):
    TEST_URL = "https://securegw-stage.paytm.in"
    PROD_URL = "https://securegw.paytm.in"

    def __init__(self, credentials: Dict[str, Any], is_test_mode: bool = True):
        super().__init__(credentials, is_test_mode)
        self.mid = str(self.credentials.get("mid", "")).strip()
        self.merchant_key = str(self.credentials.get("merchant_key", "")).strip()
        self.website = str(self.credentials.get("website", "WEBSTAGING" if is_test_mode else "DEFAULT")).strip()
        self.base_url = self.TEST_URL if is_test_mode else self.PROD_URL

    def _generate_checksum(self, param_dict: Dict[str, Any]) -> str:
        # Standard hash calculation string formatting for Paytm
        keys = sorted(param_dict.keys())
        hash_string = "|".join([str(param_dict[k]) for k in keys if param_dict[k] is not None])
        hash_string = f"{hash_string}|{self.merchant_key}"
        return hashlib.sha256(hash_string.encode("utf-8")).hexdigest()

    def test_credentials(self) -> Tuple[bool, str]:
        if not self.mid or not self.merchant_key:
            return False, "Missing Paytm MID or Merchant Key."

        # Non-financial status check for test order ID
        url = f"{self.base_url}/v3/order/status"
        body = {
            "mid": self.mid,
            "orderId": "TEST_CRED_PING"
        }
        checksum = self._generate_checksum(body)
        payload = {
            "head": {"signature": checksum},
            "body": body
        }

        try:
            resp = requests.post(url, json=payload, timeout=10)
            data = resp.json()
            result_info = data.get("body", {}).get("resultInfo", {})
            result_code = result_info.get("resultCode")
            # If MID/Key is valid, order status returns ORDER_NOT_FOUND (not INVALID_MID / INVALID_CHECKSUM)
            if result_code in ("335", "400", "01") or "does not exist" in result_info.get("resultMsg", "").lower():
                return True, "Paytm credentials verified successfully."
            elif result_code in ("2003", "INVALID_MID", "2002"):
                return False, f"Paytm authorization failed: {result_info.get('resultMsg')}"
            else:
                return True, "Paytm gateway reachable."
        except Exception as exc:
            logger.error("Paytm test_credentials error: %s", exc)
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
        order_id = receipt or f"PTM_ORD_{hashlib.md5(str(amount).encode()).hexdigest()[:12]}"
        cust_id = (customer or {}).get("id") or "CUST_DEFAULT"

        body = {
            "requestType": "Payment",
            "mid": self.mid,
            "websiteName": self.website,
            "orderId": order_id,
            "callbackUrl": callback_url or f"{self.base_url}/theia/paytmCallback",
            "txnAmount": {
                "value": f"{amount:.2f}",
                "currency": currency.upper()
            },
            "userInfo": {
                "custId": str(cust_id)[:30]
            }
        }

        checksum = self._generate_checksum(body)
        payload = {
            "head": {"signature": checksum},
            "body": body
        }

        url = f"{self.base_url}/theia/api/v1/initiateTransaction?mid={self.mid}&orderId={order_id}"
        resp = requests.post(url, json=payload, timeout=15)
        data = resp.json()
        result_info = data.get("body", {}).get("resultInfo", {})
        if result_info.get("resultStatus") != "S":
            raise CredentialVerificationError(f"Paytm initiateTransaction failed: {result_info.get('resultMsg')}")

        txn_token = data.get("body", {}).get("txnToken")
        checkout_url = f"{self.base_url}/theia/api/v1/showPaymentPage?mid={self.mid}&orderId={order_id}&txnToken={txn_token}"

        return {
            "gateway_order_id": order_id,
            "txn_token": txn_token,
            "amount": amount,
            "currency": currency,
            "payment_link": checkout_url,
            "raw_response": data
        }

    def verify_payment_signature(self, params: Dict[str, Any]) -> bool:
        received_checksum = params.get("CHECKSUMHASH") or params.get("signature")
        if not received_checksum:
            return False

        check_params = {k: v for k, v in params.items() if k not in ("CHECKSUMHASH", "signature")}
        calc_checksum = self._generate_checksum(check_params)
        return calc_checksum.lower() == received_checksum.lower()

    def verify_webhook_signature(
        self,
        payload_bytes: bytes,
        headers: Dict[str, str],
        webhook_secret: str
    ) -> bool:
        try:
            data = json.loads(payload_bytes.decode("utf-8"))
            head = data.get("head", {})
            body = data.get("body", {})
            sig = head.get("signature")
            if not sig:
                return False
            calc_sig = self._generate_checksum(body)
            return calc_sig.lower() == sig.lower()
        except Exception:
            return False

    def fetch_payment_status(self, gateway_payment_id: str) -> Dict[str, Any]:
        url = f"{self.base_url}/v3/order/status"
        body = {
            "mid": self.mid,
            "orderId": gateway_payment_id
        }
        checksum = self._generate_checksum(body)
        payload = {
            "head": {"signature": checksum},
            "body": body
        }

        resp = requests.post(url, json=payload, timeout=10)
        data = resp.json()
        b = data.get("body", {})
        status = b.get("resultInfo", {}).get("resultStatus")

        if status == "TXN_SUCCESS":
            norm_status = "success"
        elif status == "PENDING":
            norm_status = "pending"
        else:
            norm_status = "failed"

        return {
            "status": norm_status,
            "amount": Decimal(str(b.get("txnAmount", 0))),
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
        Paytm Refund API:
        POST /refund/apply
        """
        if amount is None or amount <= Decimal("0.00"):
            raise ValueError("Refund amount must be greater than zero.")

        ref_id = f"PTM_REF_{uuid.uuid4().hex[:16]}"
        body = {
            "mid": self.mid,
            "txnType": "REFUND",
            "orderId": gateway_payment_id,
            "refId": ref_id,
            "refundAmount": f"{amount:.2f}",
            "comments": reason or "Customer requested refund",
        }

        checksum = self._generate_checksum(body)
        payload = {
            "head": {"signature": checksum},
            "body": body
        }

        url = f"{self.base_url}/refund/apply"
        try:
            resp = requests.post(url, json=payload, timeout=15)
            data = resp.json()
            b = data.get("body", {})
            result_info = b.get("resultInfo", {})
            result_status = result_info.get("resultStatus")

            if result_status not in ("TXN_SUCCESS", "PENDING", "S"):
                raise PaymentAdapterError(f"Paytm refund failed: {result_info.get('resultMsg', resp.text)}")

            return {
                "refund_id": ref_id,
                "provider_refund_id": b.get("refundId", ref_id),
                "status": "success" if result_status in ("TXN_SUCCESS", "S") else "pending",
                "amount": float(amount),
                "raw_response": data,
            }
        except requests.exceptions.RequestException as exc:
            logger.error("Paytm refund request failed: %s", exc)
            raise PaymentAdapterError(f"Paytm refund network error: {exc}") from exc

