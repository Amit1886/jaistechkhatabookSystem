"""Fail-closed safety controls used exclusively by ``khatapro.test_settings``.

This module deliberately does not create fake provider successes.  A test must
patch a boundary with a local fake, or use ``allow_test_double`` explicitly.
"""
from __future__ import annotations

import contextlib
import os
import socket
from contextvars import ContextVar


class TestSafetyViolation(RuntimeError):
    """Raised when a test would cross a real-world safety boundary."""


_allow_test_double: ContextVar[bool] = ContextVar("allow_test_double", default=False)
_installed = False

# These are deliberately names, never values: errors must not disclose secrets.
_CREDENTIAL_VARIABLES = (
    "RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET", "RAZORPAY_WEBHOOK_SECRET",
    "FAST2SMS_API_KEY", "GOOGLE_SMS_API_KEY", "GOOGLE_RBM_API_KEY", "RCS_API_KEY",
    "WA_GATEWAY_API_KEY", "WHATSAPP_GATEWAY_API_KEY", "GATEWAY_API_KEY",
    "TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "ULTRAMSG_TOKEN",
    "CASHFREE_CLIENT_ID", "CASHFREE_CLIENT_SECRET", "PAYU_MERCHANT_KEY",
    "PHONEPE_MERCHANT_ID", "PHONEPE_SALT_KEY", "SHIPROCKET_TOKEN",
)


def test_safety_enabled() -> bool:
    try:
        from django.conf import settings
        return bool(getattr(settings, "TEST_SAFETY_MODE", False))
    except Exception:
        return os.getenv("BILLENTRA_TEST_SAFETY_MODE") == "1"


def _unsafe_credential_name() -> str | None:
    for name in _CREDENTIAL_VARIABLES:
        value = (os.getenv(name) or "").strip()
        if not value:
            continue
        lowered = value.lower()
        # Test keys are accepted only where their provider has an unambiguous
        # public convention. Everything else must be absent or supplied by a
        # local test double at the call boundary.
        if name == "RAZORPAY_KEY_ID" and value.startswith("rzp_test_"):
            continue
        if "test" in lowered or "fake" in lowered or "dummy" in lowered or "mock" in lowered:
            continue
        return name
    return None


def validate_test_safety_configuration() -> None:
    """Validate test-mode invariants without logging any credential values."""
    if os.getenv("BILLENTRA_TEST_SAFETY_MODE") != "1":
        raise TestSafetyViolation("Test settings require BILLENTRA_TEST_SAFETY_MODE=1.")
    unsafe = _unsafe_credential_name()
    if unsafe:
        raise TestSafetyViolation(f"Unsafe provider credential is present in test mode: {unsafe}.")


def _blocked_network(*_args, **_kwargs):
    raise TestSafetyViolation("External network access is blocked by test-only safety mode.")


def install_network_guard() -> None:
    """Block raw sockets and Requests only after test settings select this mode."""
    global _installed
    if not test_safety_enabled() or _installed:
        return
    import requests

    original_request = requests.sessions.Session.request
    original_connect = socket.socket.connect
    original_create_connection = socket.create_connection
    original_socketpair = socket.socketpair

    def guarded_request(self, *args, **kwargs):
        if _allow_test_double.get():
            return original_request(self, *args, **kwargs)
        return _blocked_network(*args, **kwargs)

    def guarded_connect(self, *args, **kwargs):
        if _allow_test_double.get():
            return original_connect(self, *args, **kwargs)
        return _blocked_network(*args, **kwargs)

    def guarded_create_connection(*args, **kwargs):
        if _allow_test_double.get():
            return original_create_connection(*args, **kwargs)
        return _blocked_network(*args, **kwargs)

    def guarded_socketpair(*args, **kwargs):
        with allow_test_double():
            return original_socketpair(*args, **kwargs)

    requests.sessions.Session.request = guarded_request
    socket.socket.connect = guarded_connect
    socket.create_connection = guarded_create_connection
    socket.socketpair = guarded_socketpair
    _installed = True


@contextlib.contextmanager
def allow_test_double():
    """Opt in a local fake; this never fabricates a provider response itself."""
    if not test_safety_enabled():
        yield
        return
    token = _allow_test_double.set(True)
    try:
        yield
    finally:
        _allow_test_double.reset(token)


def require_provider_client_initialization(provider: str, credentials: dict | None = None) -> None:
    if not test_safety_enabled():
        return
    if _allow_test_double.get() or bool((credentials or {}).get("__test_fake__")):
        return
    raise TestSafetyViolation(f"Real provider client initialization is blocked in test mode: {provider}.")


def require_outbound_dispatch(channel: str) -> None:
    if test_safety_enabled() and not _allow_test_double.get():
        raise TestSafetyViolation(f"Outbound {channel} dispatch is blocked in test mode.")


def require_financial_debit(domain: str) -> None:
    if test_safety_enabled() and not _allow_test_double.get():
        raise TestSafetyViolation(f"{domain} debit is blocked in test mode.")
