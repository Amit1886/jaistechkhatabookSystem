from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from billing.models import FeatureRegistry, Plan, PlanFeature, PlanPermissions, Subscription
from billing.services import sync_feature_registry

from printer_config.models import PrintDocumentType, PrintTemplate, UserPrintTemplate
from printer_config.services.document_resolver import (
    DocumentContextBuilder,
    DocumentTemplateRenderer,
    DocumentTemplateResolver,
)

User = get_user_model()


class UniversalDocumentTemplateTests(TestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(username="tpl_user_a", email="a@test.local", password="Password123!")
        self.user_b = User.objects.create_user(username="tpl_user_b", email="b@test.local", password="Password123!")
        self.admin = User.objects.create_superuser(username="tpl_admin", email="adm@test.local", password="Password123!")

        plan = Plan.objects.create(name="UT Enterprise", price=999)
        PlanPermissions.objects.get_or_create(plan=plan)
        sync_feature_registry()
        for feat in FeatureRegistry.objects.all():
            PlanFeature.objects.update_or_create(plan=plan, feature=feat, defaults={"enabled": True})
        now = timezone.now()
        Subscription.objects.create(
            user=self.user_a,
            plan=plan,
            status="active",
            start_date=now,
            end_date=now + timedelta(days=30),
        )

        self.inv_a = PrintTemplate.objects.create(name="Invoice Format A", slug="ut-inv-a", document_type=PrintDocumentType.INVOICE, html_template="<div>INV-A</div>", is_active=True)
        self.ord_b = PrintTemplate.objects.create(name="Order Format B", slug="ut-ord-b", document_type=PrintDocumentType.ORDER_SLIP, html_template="<div>ORD-B</div>", is_active=True)
        self.rec_c = PrintTemplate.objects.create(name="Receipt Format C", slug="ut-rec-c", document_type=PrintDocumentType.RECEIPT, html_template="<div>REC-C</div>", is_active=True)

    def test_01_to_06_independent_category_resolution(self):
        UserPrintTemplate.objects.create(user=self.user_a, document_type=PrintDocumentType.INVOICE, template=self.inv_a, is_default=True)
        UserPrintTemplate.objects.create(user=self.user_a, document_type=PrintDocumentType.ORDER_SLIP, template=self.ord_b, is_default=True)
        UserPrintTemplate.objects.create(user=self.user_a, document_type=PrintDocumentType.RECEIPT, template=self.rec_c, is_default=True)

        self.assertEqual(DocumentTemplateResolver.resolve(document_category=PrintDocumentType.INVOICE, user=self.user_a), self.inv_a)
        self.assertEqual(DocumentTemplateResolver.resolve(document_category=PrintDocumentType.ORDER_SLIP, user=self.user_a), self.ord_b)
        self.assertEqual(DocumentTemplateResolver.resolve(document_category=PrintDocumentType.RECEIPT, user=self.user_a), self.rec_c)

    def test_07_08_admin_publish_does_not_overwrite_user_assignment(self):
        UserPrintTemplate.objects.create(user=self.user_a, document_type=PrintDocumentType.INVOICE, template=self.inv_a, is_default=True)
        inv_z = PrintTemplate.objects.create(name="Invoice Format Z", slug="ut-inv-z", document_type=PrintDocumentType.INVOICE, html_template="<div>INV-Z</div>", is_active=True, created_by=self.admin)

        avail = DocumentTemplateResolver.list_available(document_category=PrintDocumentType.INVOICE, user=self.user_a)
        self.assertIn(inv_z, avail)
        self.assertEqual(DocumentTemplateResolver.resolve(document_category=PrintDocumentType.INVOICE, user=self.user_a), self.inv_a)

    def test_09_tenant_isolation_private_templates(self):
        priv_a = PrintTemplate.objects.create(name="Private A", slug="ut-priv-a", document_type=PrintDocumentType.INVOICE, is_active=True, created_by=self.user_a)
        avail_b = DocumentTemplateResolver.list_available(document_category=PrintDocumentType.INVOICE, user=self.user_b)
        self.assertNotIn(priv_a, avail_b)

    def test_20_disabled_template_safe_fallback(self):
        disabled = PrintTemplate.objects.create(name="Disabled", slug="ut-disabled", document_type=PrintDocumentType.INVOICE, is_active=False)
        UserPrintTemplate.objects.create(user=self.user_a, document_type=PrintDocumentType.INVOICE, template=disabled, is_default=True)
        resolved = DocumentTemplateResolver.resolve(document_category=PrintDocumentType.INVOICE, user=self.user_a)
        self.assertIsNotNone(resolved)
        self.assertNotEqual(resolved, disabled)
        self.assertTrue(resolved.is_active)
        self.assertEqual(resolved.document_type, PrintDocumentType.INVOICE)

    def test_renderer_and_ui_routes(self):
        ctx = DocumentContextBuilder.build(document_category=PrintDocumentType.INVOICE, extra={"document_title": "Test"})
        html = DocumentTemplateRenderer.render(template_obj=self.inv_a, fallback_template="printer/retail_invoice.html", context=ctx)
        self.assertIn("INV-A", html)
        self.client.force_login(self.user_a)
        self.assertEqual(self.client.get(reverse("document_templates_settings")).status_code, 200)
        self.assertEqual(self.client.get(reverse("print_settings_view")).status_code, 200)
        self.assertEqual(self.client.get(reverse("admin_document_templates")).status_code, 302)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("admin_document_templates")).status_code, 200)
