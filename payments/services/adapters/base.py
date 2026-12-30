"""
payments/services/adapters/base.py

Abstract base class for payment gateway adapters.
Standardizes integration for Razorpay, PhonePe, Paytm, PayU, and Cashfree.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Tuple
from decimal import Decimal


class PaymentAdapterError(Exception):
    """Base exception for payment gateway adapter errors."""
    pass


class InvalidSignatureError(PaymentAdapterError):
    """Raised when a webhook or callback signature fails verification."""
    pass


class CredentialVerificationError(PaymentAdapterError):
    """Raised when provider API credentials fail test verification."""
    pass


class BasePaymentGatewayAdapter(ABC):
    """
    Standard interface for all multi-tenant payment gateway adapters.
    """

    def __init__(self, credentials: Dict[str, Any], is_test_mode: bool = True):
        from khatapro.test_safety import require_provider_client_initialization
        require_provider_client_initialization("payment_gateway", credentials)
        self.credentials = credentials or {}
        self.is_test_mode = is_test_mode

    @abstractmethod
    def test_credentials(self) -> Tuple[bool, str]:
        """
        Verify credentials using the provider's official lightweight test/ping API.
        Must NEVER execute real monetary debits or create paid transactions.
        Returns: (success: bool, message: str)
        """
        pass

    @abstractmethod
    def create_order(
        self,
        *,
        amount: Decimal,
        currency: str,
        receipt: str,
        customer: Optional[Dict[str, Any]] = None,
        notes: Optional[Dict[str, str]] = None,
        callback_url: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Create a checkout session or order on the provider gateway.
        Returns dictionary containing:
          - 'gateway_order_id': Unique order/token on gateway
          - 'amount': Decimal or paise
          - 'currency': 'INR'
          - 'payment_link': Optional direct payment/checkout URL
          - 'raw_response': Provider raw response for client checkout SDK
        """
        pass

    @abstractmethod
    def verify_payment_signature(self, params: Dict[str, Any]) -> bool:
        """
        Verify payment return callback signatures (e.g. Razorpay client checkout response).
        """
        pass

    @abstractmethod
    def verify_webhook_signature(
        self,
        payload_bytes: bytes,
        headers: Dict[str, str],
        webhook_secret: str
    ) -> bool:
        """
        Verify cryptographic signature of an inbound webhook notification.
        """
        pass

    @abstractmethod
    def fetch_payment_status(self, gateway_payment_id: str) -> Dict[str, Any]:
        """
        Reconcile payment status directly from provider API.
        Returns normalized status: 'success', 'pending', 'failed', 'refunded'.
        """
        pass

    def refund_payment(
        self,
        gateway_payment_id: str,
        amount: Optional[Decimal] = None,
        reason: str = ""
    ) -> Dict[str, Any]:
        """
        Process a partial or full refund on the provider where supported.
        """
        raise NotImplementedError("Refunds are not implemented for this provider.")

