from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone

from commerce.models import Order, DocumentShareLink, DocumentShareAudit
from khataapp.models import Party, UserProfile


class PersistentDocumentShareTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner_a = User.objects.create_superuser(
            username="owner_a_24824",
            email="ownera24824@example.com",
            password="Password123!",
        )
        self.owner_b = User.objects.create_superuser(
            username="owner_b_24824",
            email="ownerb24824@example.com",
            password="Password123!",
        )
        UserProfile.objects.get_or_create(user=self.owner_a, defaults={"business_name": "Biz A 24824"})
        UserProfile.objects.get_or_create(user=self.owner_b, defaults={"business_name": "Biz B 24824"})
        self.party_a = Party.objects.create(owner=self.owner_a, name="Party A 24824")
        self.order_a = Order.objects.create(
            owner=self.owner_a,
            party=self.party_a,
            order_type="sale",
            invoice_number="INV-24824-A1",
            status="confirmed",
        )
        self.client_a = Client()
        self.client_a.force_login(self.owner_a)
        self.client_b = Client()
        self.client_b.force_login(self.owner_b)

    def test_share_lifecycle_persistent_revocation_and_cache_clear(self):
        create_url = reverse("commerce:order_create_share_link", args=[self.order_a.id])
        resp = self.client_a.post(create_url)
        self.assertEqual(resp.status_code, 200, f"Redirected to: {resp.get('Location')}")
        data = resp.json()
        self.assertTrue(data["ok"])
        share_id = data["share_id"]
        shared_url = data["url"]
        revoke_url = data["revoke_url"]

        # Access before revocation
        anon = Client()
        r_ok = anon.get(shared_url)
        self.assertEqual(r_ok.status_code, 200)
        self.assertEqual(r_ok["Cache-Control"], "no-store")
        self.assertEqual(r_ok.json()["invoice_number"], "INV-24824-A1")

        # Cross-tenant revocation attempt must fail (404)
        r_cross = self.client_b.post(revoke_url)
        self.assertEqual(r_cross.status_code, 404)

        # Owner revokes
        r_rev = self.client_a.post(revoke_url)
        self.assertEqual(r_rev.status_code, 200)
        self.assertTrue(r_rev.json()["revoked"])

        # Clear cache to prove revocation is DB-backed, not cache-dependent
        cache.clear()
        r_after = anon.get(shared_url)
        self.assertEqual(r_after.status_code, 403)
        self.assertIn("revoked", r_after.content.decode().lower())

        # Audit trail recorded
        self.assertTrue(
            DocumentShareAudit.objects.filter(
                share_link_id=share_id, event_type=DocumentShareAudit.EventType.REVOKED
            ).exists()
        )
        self.assertTrue(
            DocumentShareAudit.objects.filter(
                share_link_id=share_id, event_type=DocumentShareAudit.EventType.DENIED
            ).exists()
        )

    def test_expired_and_tampered_tokens_rejected(self):
        create_url = reverse("commerce:order_create_share_link", args=[self.order_a.id])
        data = self.client_a.post(create_url).json()
        share_id = data["share_id"]
        shared_url = data["url"]

        # Force DB expiry
        DocumentShareLink.objects.filter(pk=share_id).update(
            expires_at=timezone.now() - timedelta(minutes=5)
        )
        anon = Client()
        r_exp = anon.get(shared_url)
        self.assertEqual(r_exp.status_code, 403)
        self.assertIn("expired", r_exp.content.decode().lower())

        # Tampered token
        r_bad = anon.get(reverse("commerce:order_shared_view", args=["tampered-token-123"]))
        self.assertEqual(r_bad.status_code, 403)

    def test_csv_and_xlsx_export_regression(self):
        r_csv = self.client_a.get(reverse("commerce:orders_export_csv"))
        self.assertEqual(r_csv.status_code, 200)
        self.assertIn("text/csv", r_csv["Content-Type"])
        self.assertIn("INV-24824-A1", r_csv.content.decode())

        r_xlsx = self.client_a.get(reverse("commerce:orders_export_xlsx"))
        self.assertEqual(r_xlsx.status_code, 200)
        self.assertIn("spreadsheetml.sheet", r_xlsx["Content-Type"])
        self.assertTrue(r_xlsx.content.startswith(b"PK"))

    def test_unauthenticated_and_non_owner_branch_gating(self):
        User = get_user_model()
        # Unauthenticated share creation -> 302 login redirect, no DB record
        anon = Client()
        create_url = reverse("commerce:order_create_share_link", args=[self.order_a.id])
        r_anon = anon.post(create_url)
        self.assertEqual(r_anon.status_code, 302)
        self.assertFalse(DocumentShareLink.objects.filter(order=self.order_a).exists())

        # Non-owner / different-branch user (non-superuser) cannot create or revoke
        other_user = User.objects.create_user(
            username="branch_b_user_24827",
            email="branchb24827@example.com",
            password="Password123!",
        )
        UserProfile.objects.get_or_create(user=other_user, defaults={"business_name": "Branch B"})
        c_other = Client()
        c_other.force_login(other_user)
        r_other = c_other.post(create_url)
        self.assertIn(r_other.status_code, (302, 403, 404))
        self.assertFalse(DocumentShareLink.objects.filter(order=self.order_a).exists())

    def test_missing_subscription_redirects_to_upgrade_and_preserves_existing_share(self):
        User = get_user_model()
        # Non-staff owner without active subscription/entitlement
        unsub_owner = User.objects.create_user(
            username="unsub_owner_24828",
            email="unsub24828@example.com",
            password="Password123!",
        )
        UserProfile.objects.get_or_create(user=unsub_owner, defaults={"business_name": "Unsub Biz"})
        party_u = Party.objects.create(owner=unsub_owner, name="Unsub Party")
        order_u = Order.objects.create(
            owner=unsub_owner,
            party=party_u,
            order_type="sale",
            invoice_number="INV-24828-UNSUB",
            status="confirmed",
        )
        c_unsub = Client()
        c_unsub.force_login(unsub_owner)
        r_denial = c_unsub.post(reverse("commerce:order_create_share_link", args=[order_u.id]))
        self.assertEqual(r_denial.status_code, 302)
        self.assertIn(reverse("billing:upgrade_plan"), r_denial.get("Location", ""))
        self.assertFalse(DocumentShareLink.objects.filter(order=order_u).exists())
        self.assertFalse(
            DocumentShareAudit.objects.filter(
                actor=unsub_owner, event_type=DocumentShareAudit.EventType.CREATED
            ).exists()
        )

    def test_sales_voucher_tenant_isolation(self):
        from commerce.models import SalesVoucher
        sv = SalesVoucher.objects.create(
            invoice_no=24842,
            party=self.party_a,
            order=self.order_a,
            total_amount=500,
        )
        # Owner A allowed
        self.assertEqual(self.client_a.get(reverse("commerce:sales_voucher_detail", args=[sv.invoice_no])).status_code, 200)
        self.assertEqual(self.client_a.get(reverse("commerce:sales_voucher_print", args=[sv.invoice_no])).status_code, 200)
        self.assertEqual(self.client_a.get(reverse("commerce:sales_voucher_download", args=[sv.invoice_no])).status_code, 200)
        # Tenant B (even superuser bypassing FeatureGateMiddleware) denied with 404
        self.assertEqual(self.client_b.get(reverse("commerce:sales_voucher_detail", args=[sv.invoice_no])).status_code, 404)
        self.assertEqual(self.client_b.get(reverse("commerce:sales_voucher_print", args=[sv.invoice_no])).status_code, 404)
        self.assertEqual(self.client_b.get(reverse("commerce:sales_voucher_download", args=[sv.invoice_no])).status_code, 404)

    def test_purchase_order_authorization_and_unentitled_redirects(self):
        po = Order.objects.create(
            owner=self.owner_a,
            party=self.party_a,
            order_type="purchase",
            invoice_number="PO-24868-A1",
            status="confirmed",
        )
        # Owner A allowed
        self.assertEqual(self.client_a.get(reverse("commerce:order_detail", args=[po.id])).status_code, 200)
        self.assertEqual(self.client_a.get(reverse("commerce:purchase_order_print", args=[po.id])).status_code, 200)
        # Cross-tenant superuser denied with 404
        self.assertEqual(self.client_b.get(reverse("commerce:order_detail", args=[po.id])).status_code, 404)
        self.assertEqual(self.client_b.get(reverse("commerce:purchase_order_print", args=[po.id])).status_code, 404)
        # Unentitled ordinary user redirected to upgrade_plan (302)
        User = get_user_model()
        unentitled = User.objects.create_user(username="unentitled_24868", email="unent24868@example.com", password="Password123!")
        c_un = Client()
        c_un.force_login(unentitled)
        r_po = c_un.get(reverse("commerce:purchase_order_print", args=[po.id]))
        self.assertEqual(r_po.status_code, 302)
        self.assertIn(reverse("billing:upgrade_plan"), r_po.get("Location", ""))
