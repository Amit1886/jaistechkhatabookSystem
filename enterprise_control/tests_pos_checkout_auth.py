"""
Step 2G Phase B — POS checkout authorization tests (FastAPI).

Verifies that ``POST /fastapi/super-app/pos/checkout`` is protected by:
  * JWT access-token authentication (401 on missing/invalid/wrong-type token)
  * canonical APGS RBAC (``pos_create``) enforcement (403 on deny)
  * ABAC narrowing via ``get_effective_abac_decision`` (403 on ABAC deny)
  * a narrowly-scoped fail-closed ABAC guard (403 when ABAC evaluation errors,
    with no checkout / payment side effects)
  * correct pass-through for authorized users (200 + existing payload)

Uses ``khatapro.test_settings`` (file-based ``test_db.sqlite3``; a fail-closed
guard in test_settings prevents touching the live DB).

``TransactionTestCase`` is required (not ``TestCase``) because the FastAPI
``TestClient`` runs the ASGI app in a separate thread: Django's
transactional ``TestCase`` wraps each test in a transaction whose uncommitted
data is invisible to the TestClient thread, causing "user_not_found".
"""

from __future__ import annotations

from unittest import mock

from django.core.cache import cache
from django.test import TransactionTestCase

from fastapi.testclient import TestClient

from fastapi_app.auth.token_utils import create_access_token, create_refresh_token
from fastapi_app.main import app

from saas.models import PermissionNode, UserPermissionOverride
from saas.utils.apgs import apgs_has_permission
from saas.utils.apgs import _get_version
from enterprise_control.abac_service import create_abac_rule, get_effective_abac_decision
from enterprise_control.rbac_service import _invalidate_user_cache

from django.contrib.auth import get_user_model

User = get_user_model()

POS_CHECKOUT_PATH = "/super-app/pos/checkout"
PERM_KEY = "pos_create"
VALID_PAYLOAD = {
    "tenant_id": "demo",
    "business_id": "biz_demo",
    "store_id": "store_main",
    "terminal_id": "pos_01",
    "payment_method": "upi",
    "lines": [
        {"sku": "SKU-1", "name": "Item A", "qty": 2, "price": 100.0, "tax_rate": 0.18},
    ],
}


class PosCheckoutAuthTests(TransactionTestCase):
    """Integration tests for POS checkout authorization."""

    def setUp(self):
        cache.clear()
        from enterprise_control.management.commands.seed_enterprise_control import (
            Command as SeedCommand,
        )
        SeedCommand().handle()
        self.pos_create_node = PermissionNode.objects.get(key=PERM_KEY)

        # Regular user (no permissions by default)
        self.user = User.objects.create_user(
            email="pos_user@example.com",
            password="pass12345",
            username="pos_user",
            mobile="9900001111",
        )

        # Staff user — used as the *actor* for create_abac_rule
        self.owner = User.objects.create_user(
            email="admin@example.com",
            password="pass12345",
            username="pos_admin",
            mobile="9900000000",
        )
        self.owner.is_staff = True
        self.owner.save(update_fields=["is_staff"])

        self.client = TestClient(app)

    # ------------------------------------------------------------------
    #  Helpers
    # ------------------------------------------------------------------
    def _grant(self, user=None, effect="allow"):
        user = user or self.user
        UserPermissionOverride.objects.create(
            user=user,
            seller_id=None,
            permission=self.pos_create_node,
            effect=effect,
        )
        _invalidate_user_cache(user.id, seller_id=None)
        cache.clear()

    def _access_token(self, user):
        return create_access_token(user=user)

    def _auth_headers(self, user):
        return {"Authorization": f"Bearer {self._access_token(user)}"}

    # ------------------------------------------------------------------
    #  1. No token → 401
    # ------------------------------------------------------------------
    def test_no_token_returns_401(self):
        resp = self.client.post(POS_CHECKOUT_PATH, json=VALID_PAYLOAD)
        self.assertEqual(resp.status_code, 401, resp.text)
        self.assertNotIn("invoice_id", resp.json())

    # ------------------------------------------------------------------
    #  2. Invalid token → 401
    # ------------------------------------------------------------------
    def test_invalid_token_returns_401(self):
        resp = self.client.post(
            POS_CHECKOUT_PATH,
            json=VALID_PAYLOAD,
            headers={"Authorization": "Bearer garbage_token.xyz"},
        )
        self.assertEqual(resp.status_code, 401, resp.text)
        self.assertNotIn("invoice_id", resp.json())

    # ------------------------------------------------------------------
    #  3. Wrong-type token (refresh) → 401
    # ------------------------------------------------------------------
    def test_refresh_token_returns_401(self):
        refresh = create_refresh_token(user=self.user)
        resp = self.client.post(
            POS_CHECKOUT_PATH,
            json=VALID_PAYLOAD,
            headers={"Authorization": f"Bearer {refresh}"},
        )
        self.assertEqual(resp.status_code, 401, resp.text)
        self.assertNotIn("invoice_id", resp.json())

    # ------------------------------------------------------------------
    #  4. Authenticated user without pos_create → 403
    # ------------------------------------------------------------------
    def test_authenticated_without_pos_create_returns_403(self):
        headers = self._auth_headers(self.user)
        resp = self.client.post(POS_CHECKOUT_PATH, json=VALID_PAYLOAD, headers=headers)
        self.assertEqual(resp.status_code, 403, resp.text)
        self.assertNotIn("invoice_id", resp.json())

    # ------------------------------------------------------------------
    #  5. APGS DENY → 403
    # ------------------------------------------------------------------
    def test_apgs_deny_returns_403(self):
        self._grant(effect=UserPermissionOverride.EFFECT_DENY)
        self.assertFalse(apgs_has_permission(self.user, PERM_KEY))
        headers = self._auth_headers(self.user)
        resp = self.client.post(POS_CHECKOUT_PATH, json=VALID_PAYLOAD, headers=headers)
        self.assertEqual(resp.status_code, 403, resp.text)
        self.assertNotIn("invoice_id", resp.json())

    # ------------------------------------------------------------------
    #  6. ABAC DENY → 403
    # ------------------------------------------------------------------
    def test_abac_deny_returns_403(self):
        self._grant(effect=UserPermissionOverride.EFFECT_ALLOW)
        self.assertTrue(apgs_has_permission(self.user, PERM_KEY))
        create_abac_rule(
            PERM_KEY,
            self.owner,
            user=self.user,
            effect="deny",
            conditions=[],
        )
        cache.clear()
        headers = self._auth_headers(self.user)
        resp = self.client.post(POS_CHECKOUT_PATH, json=VALID_PAYLOAD, headers=headers)
        self.assertEqual(resp.status_code, 403, resp.text)
        self.assertNotIn("invoice_id", resp.json())

    # ------------------------------------------------------------------
    #  7. ABAC evaluation exception → 403, no side effects
    # ------------------------------------------------------------------
    def test_abac_exception_returns_403_no_side_effects(self):
        self._grant(effect=UserPermissionOverride.EFFECT_ALLOW)
        self.assertTrue(apgs_has_permission(self.user, PERM_KEY))
        with mock.patch(
            "enterprise_control.abac_service.get_effective_abac_decision",
            side_effect=RuntimeError("simulated ABAC backend error"),
        ):
            headers = self._auth_headers(self.user)
            resp = self.client.post(
                POS_CHECKOUT_PATH, json=VALID_PAYLOAD, headers=headers
            )
        self.assertEqual(resp.status_code, 403, resp.text)
        body = resp.json()
        self.assertNotIn("invoice_id", body)

    # ------------------------------------------------------------------
    #  8. Authorized user → existing checkout behavior preserved
    # ------------------------------------------------------------------
    def test_authorized_user_checkout_succeeds(self):
        self._grant(effect=UserPermissionOverride.EFFECT_ALLOW)
        self.assertTrue(apgs_has_permission(self.user, PERM_KEY))
        headers = self._auth_headers(self.user)
        resp = self.client.post(POS_CHECKOUT_PATH, json=VALID_PAYLOAD, headers=headers)
        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        self.assertTrue(body["ok"])
        self.assertIn("invoice_id", body)
        self.assertTrue(body["invoice_id"].startswith("INV-"))
        self.assertEqual(body["tenant_id"], "demo")
        self.assertEqual(body["business_id"], "biz_demo")
        self.assertEqual(body["total"], 236.0)
        self.assertEqual(body["receipt"]["thermal"], True)
        self.assertEqual(body["receipt"]["qr_payment"], True)
