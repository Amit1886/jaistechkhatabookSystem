"""
whatsapp.hub.tests.helpers
===========================
Shared test fixtures and factory functions.
"""
from __future__ import annotations

from django.contrib.auth import get_user_model

from whatsapp.models import WhatsAppAccount

User = get_user_model()


def make_user(username: str, password: str = "testpass123!") -> object:
    return User.objects.create_user(username=username, password=password, email=f"{username}@test.local")


def make_meta_account(owner, *, label="Meta Test", phone="9190000000001",
                      configured: bool = True) -> WhatsAppAccount:
    acc = WhatsAppAccount.objects.create(
        owner=owner,
        label=label,
        phone_number=phone,
        provider=WhatsAppAccount.Provider.META_CLOUD_API,
        status=WhatsAppAccount.Status.DISCONNECTED,
        is_active=True,
    )
    if configured:
        acc.meta_phone_number_id = f"FAKE_PID_{phone}"
        acc.meta_access_token    = "FAKE_TOKEN_ABC"   # EncryptedTextField stores encrypted
        acc.save(update_fields=["meta_phone_number_id", "meta_access_token"])
    return acc


def make_gateway_account(owner, *, label="Gateway Test", phone="9190000000002",
                         configured: bool = True) -> WhatsAppAccount:
    acc = WhatsAppAccount.objects.create(
        owner=owner,
        label=label,
        phone_number=phone,
        provider=WhatsAppAccount.Provider.WEB_GATEWAY,
        status=WhatsAppAccount.Status.DISCONNECTED,
        is_active=True,
    )
    if configured:
        acc.gateway_base_url = "http://localhost:3100"
        acc.save(update_fields=["gateway_base_url"])
    return acc


def make_openwa_account(owner, *, label="OpenWA Test", phone="9190000000003",
                        configured: bool = True) -> WhatsAppAccount:
    """
    Factory for OPENWA provider accounts used in unit tests.

    session_id uses a phone-derived prefix so concurrent tests do not
    share session namespaces.
    """
    acc = WhatsAppAccount.objects.create(
        owner=owner,
        label=label,
        phone_number=phone,
        provider=WhatsAppAccount.Provider.OPENWA,
        status=WhatsAppAccount.Status.DISCONNECTED,
        is_active=True,
    )
    if configured:
        # Use a unique, deterministic session_id per test account.
        acc.gateway_base_url    = "http://localhost:3100"
        acc.gateway_session_id  = f"openwa_test_{phone}"
        acc.save(update_fields=["gateway_base_url", "gateway_session_id"])
    return acc

