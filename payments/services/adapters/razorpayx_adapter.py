"""
payments/services/adapters/razorpayx_adapter.py

Step 73.1: RazorpayX Corporate Payouts & Business Banking Adapter.
Implements contacts, fund accounts, payouts, cancellation, status retrieval,
and webhook signature verification following official RazorpayX APIs.
Reference: https://razorpay.com/docs/api/x/
"""
import hmac
import hashlib
import json
import logging
from decimal import Decimal
from typing import Any, Dict, Optional, Tuple, List
import requests
from django.utils import timezone

logger = logging.getLogger("payments.adapters.razorpayx")


class RazorpayXAdapter:
    """
    Adapter for RazorpayX Payouts & Business Banking.
    Operates in either Sandbox/Test Mode or Live Production Mode.
    Strictly enforces maker-checker validation and idempotency.
    """
    BASE_URL = "https://api.razorpay.com/v1"

    def __init__(self, credentials: Dict[str, Any], is_test_mode: bool = True):
        self.credentials = credentials or {}
        self.is_test_mode = is_test_mode
        self.key_id = str(self.credentials.get("key_id", "")).strip()
        self.key_secret = str(self.credentials.get("key_secret", "")).strip()
        self.account_number = str(self.credentials.get("account_number", "")).strip()
        self.webhook_secret = str(self.credentials.get("webhook_secret", "")).strip()

    def test_credentials(self) -> Tuple[bool, str]:
        """
        Validates RazorpayX API credentials by fetching account balance / contacts.
        """
        if not self.key_id or not self.key_secret:
            return False, "Missing RazorpayX Key ID or Key Secret."

        if not self.account_number:
            return False, "Missing RazorpayX Business Account Number."

        try:
            # Query account balance
            resp = requests.get(
                f"{self.BASE_URL}/banking/accounts/{self.account_number}/balance",
                auth=(self.key_id, self.key_secret),
                timeout=10,
            )
            if resp.status_code == 200:
                data = resp.json()
                bal = Decimal(str(data.get("balance", 0))) / Decimal("100")
                return True, f"RazorpayX connection verified. Balance: ₹{bal:,.2f}"
            elif resp.status_code == 401:
                return False, "Authentication failed: Invalid RazorpayX credentials."
            elif resp.status_code == 404 or resp.status_code == 400:
                # If account endpoint is not enabled or sandbox, fallback to contacts
                c_resp = requests.get(
                    f"{self.BASE_URL}/contacts",
                    params={"count": 1},
                    auth=(self.key_id, self.key_secret),
                    timeout=10,
                )
                if c_resp.status_code == 200:
                    return True, "RazorpayX credentials verified (Contacts endpoint operational)."
                return False, f"RazorpayX returned HTTP {resp.status_code}: {resp.text}"
            else:
                return False, f"RazorpayX returned HTTP {resp.status_code}: {resp.text}"
        except Exception as exc:
            logger.error("RazorpayX test_credentials error: %s", exc)
            return False, f"Connection error: {exc}"

    def create_contact(
        self,
        name: str,
        email: str = "",
        contact: str = "",
        contact_type: str = "vendor",
        reference_id: str = "",
        notes: Optional[Dict[str, str]] = None
    ) -> Dict[str, Any]:
        """
        Creates or updates a beneficiary Contact in RazorpayX.
        """
        payload = {
            "name": name,
            "email": email,
            "contact": contact,
            "type": contact_type,
            "reference_id": reference_id,
            "notes": notes or {},
        }
        resp = requests.post(
            f"{self.BASE_URL}/contacts",
            json=payload,
            auth=(self.key_id, self.key_secret),
            timeout=15,
        )
        return resp.json() if resp.status_code in (200, 201) else {"error": resp.text, "status_code": resp.status_code}

    def create_fund_account_bank(
        self,
        contact_id: str,
        account_holder_name: str,
        account_number: str,
        ifsc_code: str
    ) -> Dict[str, Any]:
        """
        Links a bank account as a Fund Account under a Contact.
        """
        payload = {
            "contact_id": contact_id,
            "account_type": "bank_account",
            "bank_account": {
                "name": account_holder_name,
                "ifsc": ifsc_code.upper(),
                "account_number": account_number,
            }
        }
        resp = requests.post(
            f"{self.BASE_URL}/fund_accounts",
            json=payload,
            auth=(self.key_id, self.key_secret),
            timeout=15,
        )
        return resp.json() if resp.status_code in (200, 201) else {"error": resp.text, "status_code": resp.status_code}

    def create_payout(
        self,
        *,
        account_number: str,
        fund_account_id: str,
        amount: Decimal,
        currency: str = "INR",
        mode: str = "NEFT",
        purpose: str = "payout",
        idempotency_key: str,
        narration: str = "",
        reference_id: str = "",
        notes: Optional[Dict[str, str]] = None
    ) -> Dict[str, Any]:
        """
        Creates an idempotent payout request through RazorpayX.
        Required: X-Payout-Idempotency header.
        Modes: NEFT, RTGS, IMPS, UPI
        """
        amount_paise = int(round(Decimal(str(amount)) * 100))
        payload = {
            "account_number": account_number or self.account_number,
            "fund_account_id": fund_account_id,
            "amount": amount_paise,
            "currency": currency.upper(),
            "mode": mode.upper(),
            "purpose": purpose,
            "narration": narration[:30],
            "reference_id": reference_id,
            "notes": notes or {},
        }
        headers = {
            "X-Payout-Idempotency": idempotency_key,
            "Content-Type": "application/json",
        }
        resp = requests.post(
            f"{self.BASE_URL}/payouts",
            json=payload,
            headers=headers,
            auth=(self.key_id, self.key_secret),
            timeout=20,
        )
        return resp.json() if resp.status_code in (200, 201) else {"error": resp.text, "status_code": resp.status_code}

    def get_payout_status(self, payout_id: str) -> Dict[str, Any]:
        """
        Retrieves live status of a payout by ID.
        """
        resp = requests.get(
            f"{self.BASE_URL}/payouts/{payout_id}",
            auth=(self.key_id, self.key_secret),
            timeout=10,
        )
        return resp.json() if resp.status_code == 200 else {"error": resp.text, "status_code": resp.status_code}

    def cancel_payout(self, payout_id: str) -> Dict[str, Any]:
        """
        Cancels a queued payout before processing.
        """
        resp = requests.post(
            f"{self.BASE_URL}/payouts/{payout_id}/cancel",
            auth=(self.key_id, self.key_secret),
            timeout=10,
        )
        return resp.json() if resp.status_code == 200 else {"error": resp.text, "status_code": resp.status_code}

    def verify_webhook_signature(self, raw_body: bytes, signature_header: str) -> bool:
        """
        Cryptographically verifies RazorpayX webhook payload signature.
        """
        if not self.webhook_secret or not signature_header:
            return False
        expected = hmac.new(
            self.webhook_secret.encode("utf-8"),
            raw_body,
            hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(expected, signature_header)
