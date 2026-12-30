import unittest

from django.contrib.auth import get_user_model
from django.test import Client, TestCase

from printer_config.models import PrintDocumentType, PrintTemplate, UserPrintTemplate
from printer_config.services.design_system import (
    DESIGN_TOKENS,
    LOCALE_PROFILES,
    format_locale_amount,
    format_locale_date,
    get_locale_profile,
)


class DesignSystemAndLocaleTests(unittest.TestCase):
    def test_design_tokens_present(self):
        self.assertEqual(DESIGN_TOKENS["colors"]["primary"], "#4953CF")
        self.assertIn("A4", DESIGN_TOKENS["margins_mm"])
        self.assertIn("Thermal 80mm", DESIGN_TOKENS["margins_mm"])

    def test_locale_profiles_and_formatting(self):
        self.assertEqual(len(LOCALE_PROFILES), 5)
        self.assertEqual(get_locale_profile("ar-AE")["direction"], "rtl")
        self.assertEqual(format_locale_amount(123456.78, "en-IN"), "₹1,23,456.78")
        self.assertEqual(format_locale_amount(1234.5, "en-US"), "$1,234.50")

        from datetime import date
        d = date(2026, 12, 4)
        self.assertEqual(format_locale_date(d, "en-IN"), "04-12-2026")
        self.assertEqual(format_locale_date(d, "en-US"), "12-04-2026")


from datetime import timedelta
from django.utils import timezone
from billing.models import FeatureRegistry, Plan, PlanFeature, PlanPermissions, Subscription
from billing.services import sync_feature_registry


class StudioEndpointTests(TestCase):
    def _subscribe(self, user, plan):
        now = timezone.now()
        Subscription.objects.create(
            user=user,
            plan=plan,
            status="active",
            start_date=now,
            end_date=now + timedelta(days=30),
        )

    def test_unauthenticated_redirect(self):
        c = Client()
        resp = c.get("/settings/document-templates/")
        self.assertEqual(resp.status_code, 302)

    def test_unsubscribed_user_redirected_to_billing_upgrade(self):
        User = get_user_model()
        u = User.objects.create_user(username="studio_unsub", email="studio_unsub@example.com", password="StrongPassword!0")
        c = Client()
        c.force_login(u)
        resp = c.get("/settings/document-templates/?preview=1")
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp.get("Location"), "/billing/upgrade/")

    def test_authenticated_preview_and_save_isolation(self):
        User = get_user_model()
        plan = Plan.objects.create(name="Step11 Enterprise", price=999)
        PlanPermissions.objects.get_or_create(plan=plan)
        sync_feature_registry()
        for feat in FeatureRegistry.objects.all():
            PlanFeature.objects.update_or_create(plan=plan, feature=feat, defaults={"is_enabled": True})
        u1 = User.objects.create_user(username="studio_u1", email="studio_u1@example.com", password="StrongPassword!1")
        u2 = User.objects.create_user(username="studio_u2", email="studio_u2@example.com", password="StrongPassword!2")
        self._subscribe(u1, plan)
        self._subscribe(u2, plan)

        tpl1 = PrintTemplate.objects.create(
            name="Step11 Modern",
            slug="step11-modern-test",
            document_type=PrintDocumentType.INVOICE,
            html_template="<div>{{ document_title }} - {{ document_number }}</div>",
            is_active=True,
        )
        tpl2 = PrintTemplate.objects.create(
            name="Step11 Classic",
            slug="step11-classic-test",
            document_type=PrintDocumentType.INVOICE,
            html_template="<div>Classic {{ document_title }}</div>",
            is_active=True,
        )
        c1 = Client()
        c1.force_login(u1)
        for loc in ("en-IN", "en-US", "en-GB", "de-DE", "ar-AE"):
            prev = c1.get(f"/settings/document-templates/?preview=1&document_type={PrintDocumentType.INVOICE}&template_id={tpl1.id}&locale={loc}")
            self.assertEqual(prev.status_code, 200, f"Locale {loc} failed")
            self.assertIn("<!DOCTYPE html>", prev.content.decode("utf-8"))

        save1 = c1.post(
            "/settings/document-templates/",
            {"action": "save_studio", "document_type": PrintDocumentType.INVOICE, "template_id": tpl1.id},
        )
        self.assertEqual(save1.status_code, 302)

        c2 = Client()
        c2.force_login(u2)
        save2 = c2.post(
            "/settings/document-templates/",
            {"action": "save_studio", "document_type": PrintDocumentType.INVOICE, "template_id": tpl2.id},
        )
        self.assertEqual(save2.status_code, 302)

        u1_pref = UserPrintTemplate.objects.filter(user=u1, document_type=PrintDocumentType.INVOICE, is_default=True).select_related("template").first()
        u2_pref = UserPrintTemplate.objects.filter(user=u2, document_type=PrintDocumentType.INVOICE, is_default=True).select_related("template").first()
        self.assertIsNotNone(u1_pref)
        self.assertIsNotNone(u2_pref)
        self.assertNotEqual(u1_pref.template_id, u2_pref.template_id)
        self.assertEqual(u1_pref.template.json_config.get("owner_user_id"), u1.id)
        self.assertEqual(u2_pref.template.json_config.get("owner_user_id"), u2.id)
        from printer_config.services.document_resolver import DocumentTemplateResolver
        avail_u1 = DocumentTemplateResolver.list_available(document_category=PrintDocumentType.INVOICE, user=u1)
        avail_u2 = DocumentTemplateResolver.list_available(document_category=PrintDocumentType.INVOICE, user=u2)
        self.assertIn(u1_pref.template, avail_u1)
        self.assertNotIn(u1_pref.template, avail_u2)


class BasePrintTemplateFallbackTests(unittest.TestCase):
    """Verify templates/printer/_base_print.html never raises VariableDoesNotExist on missing optional vars."""

    def test_base_print_missing_refund_amount_and_dates(self):
        from django.template.loader import render_to_string

        html = render_to_string(
            "printer/retail_invoice.html",
            {"document_title": "Invoice", "document_number": "INV-100"},
        )
        self.assertIn("INV-100", html)
        self.assertIn("0.00", html)

    def test_base_print_refund_amount_and_nonzero_total(self):
        from django.template.loader import render_to_string

        html_refund = render_to_string(
            "printer/retail_invoice.html",
            {"document_title": "Refund", "document_number": "REF-1", "refund_amount": "150.00"},
        )
        self.assertIn("150.00", html_refund)

        html_total = render_to_string(
            "printer/retail_invoice.html",
            {"document_title": "Invoice", "document_number": "INV-2", "total_amount": "499.00"},
        )
        self.assertIn("499.00", html_total)

    def test_base_print_preserves_zero_total_over_refund(self):
        from decimal import Decimal
        from django.template.loader import render_to_string

        html_int_zero = render_to_string(
            "printer/retail_invoice.html",
            {"document_title": "Invoice", "document_number": "INV-ZERO", "total_amount": 0, "refund_amount": "50.00"},
        )
        self.assertIn("Total: 0", html_int_zero)
        self.assertNotIn("50.00", html_int_zero)

        html_dec_zero = render_to_string(
            "printer/retail_invoice.html",
            {"document_title": "Invoice", "document_number": "INV-DEC0", "total_amount": Decimal("0.00"), "refund_amount": "50.00"},
        )
        self.assertIn("Total: 0.00", html_dec_zero)
        self.assertNotIn("50.00", html_dec_zero)


class EstimateTemplateCollectionTests(unittest.TestCase):
    """Verify all 10 Estimate/Quotation designs are distinct, A4 print-ready, and preserve zero amounts."""

    def test_all_10_estimate_designs_distinct_and_renderable(self):
        from django.template import Context, Template
        from printer_config.services.estimate_templates import ESTIMATE_DESIGNS, build_estimate_html

        self.assertEqual(len(ESTIMATE_DESIGNS), 20)
        layout_classes = {d["layout_class"] for d in ESTIMATE_DESIGNS}
        self.assertEqual(len(layout_classes), 20)

        for spec in ESTIMATE_DESIGNS:
            html = build_estimate_html(spec)
            rendered = Template(html).render(Context({"document_title": spec["name"], "document_number": "EST-100", "total_amount": 0}))
            self.assertIn("<!DOCTYPE html>", rendered)
            self.assertIn("@page { size: A4;", rendered)
            self.assertIn(spec["layout_class"], rendered)
            self.assertIn("Estimated Total:", rendered)
            self.assertIn(">0<", rendered.replace(" ", "").replace("\n", ""))

    def test_estimate_category_isolated_from_order_slip(self):
        from printer_config.models import PrintDocumentType, PrintTemplate
        from printer_config.services.document_resolver import DocumentTemplateResolver

        est_tpl, _ = PrintTemplate.objects.get_or_create(
            slug="est-iso-test",
            defaults={
                "name": "Est Iso",
                "document_type": PrintDocumentType.ESTIMATE,
                "html_template": "<div>EST</div>",
                "is_active": True,
            },
        )
        ord_tpl, _ = PrintTemplate.objects.get_or_create(
            slug="ord-iso-test",
            defaults={
                "name": "Ord Iso",
                "document_type": PrintDocumentType.ORDER_SLIP,
                "html_template": "<div>ORD</div>",
                "is_active": True,
            },
        )
        est_avail = DocumentTemplateResolver.list_available(document_category=PrintDocumentType.ESTIMATE)
        ord_avail = DocumentTemplateResolver.list_available(document_category=PrintDocumentType.ORDER_SLIP)
        self.assertIn(est_tpl, est_avail)
        self.assertNotIn(ord_tpl, est_avail)
        self.assertIn(ord_tpl, ord_avail)
        self.assertNotIn(est_tpl, ord_avail)


class DesignerSaveAndCloningTests(TestCase):
    """Verify Step 14.13 Designer global-cloning, private-editing, and cross-user 403."""

    def test_designer_clones_global_and_blocks_cross_user_edit(self):
        import json
        from datetime import timedelta
        from django.utils import timezone
        from billing.models import FeatureRegistry, Plan, PlanFeature, PlanPermissions, Subscription
        from billing.services import sync_feature_registry
        from printer_config.models import PrintDocumentType, PrintTemplate

        User = get_user_model()
        plan = Plan.objects.create(name="Designer Pro", price=999)
        PlanPermissions.objects.get_or_create(plan=plan)
        sync_feature_registry()
        for feat in FeatureRegistry.objects.all():
            PlanFeature.objects.update_or_create(plan=plan, feature=feat, defaults={"is_enabled": True})

        u1 = User.objects.create_user(username="des_u1", email="des_u1@example.com", password="StrongPassword!1")
        u2 = User.objects.create_user(username="des_u2", email="des_u2@example.com", password="StrongPassword!2")
        now = timezone.now()
        for u in (u1, u2):
            Subscription.objects.create(user=u, plan=plan, status="active", start_date=now, end_date=now + timedelta(days=30))

        global_tpl = PrintTemplate.objects.create(
            name="Global Est",
            slug="global-est-clone-src",
            document_type=PrintDocumentType.ESTIMATE,
            html_template="<div>GLOBAL EST</div>",
            is_active=True,
        )

        c1 = Client()
        c1.force_login(u1)
        resp = c1.post(
            "/settings/document-templates/designer/",
            data=json.dumps({
                "category": PrintDocumentType.ESTIMATE,
                "template_id": global_tpl.id,
                "name": "My Custom Est",
                "paper_size": "a4",
                "elements": [],
            }),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 200)
        clone_id = resp.json()["template_id"]
        self.assertNotEqual(clone_id, global_tpl.id)

        # User 2 cannot edit User 1's private clone
        c2 = Client()
        c2.force_login(u2)
        resp2 = c2.post(
            "/settings/document-templates/designer/",
            data=json.dumps({
                "category": PrintDocumentType.ESTIMATE,
                "template_id": clone_id,
                "name": "Hijack",
                "paper_size": "a4",
                "elements": [],
            }),
            content_type="application/json",
        )
        self.assertEqual(resp2.status_code, 403)

    def test_designer_get_selection_and_in_place_private_update(self):
        import json
        from datetime import timedelta
        from django.utils import timezone
        from billing.models import FeatureRegistry, Plan, PlanFeature, PlanPermissions, Subscription
        from billing.services import sync_feature_registry
        from printer_config.models import PrintDocumentType, PrintTemplate

        User = get_user_model()
        plan = Plan.objects.create(name="Designer Pro 14.17", price=999)
        PlanPermissions.objects.get_or_create(plan=plan)
        sync_feature_registry()
        for feat in FeatureRegistry.objects.all():
            PlanFeature.objects.update_or_create(plan=plan, feature=feat, defaults={"is_enabled": True})

        u1 = User.objects.create_user(username="des17_u1", email="des17_u1@example.com", password="StrongPassword!1")
        now = timezone.now()
        Subscription.objects.create(user=u1, plan=plan, status="active", start_date=now, end_date=now + timedelta(days=30))

        priv = PrintTemplate.objects.create(
            name="Priv Est 17",
            slug="priv-est-17",
            document_type=PrintDocumentType.ESTIMATE,
            html_template="<div>PRIV 17</div>",
            is_active=True,
            created_by=u1,
        )

        c1 = Client()
        c1.force_login(u1)
        get_resp = c1.get(f"/settings/document-templates/designer/?category={PrintDocumentType.ESTIMATE}&template_id={priv.id}")
        self.assertEqual(get_resp.status_code, 200)
        self.assertIn("Priv Est 17", get_resp.content.decode("utf-8"))

        post_resp = c1.post(
            "/settings/document-templates/designer/",
            data=json.dumps({
                "category": PrintDocumentType.ESTIMATE,
                "template_id": priv.id,
                "name": "Priv Est 17 Updated",
                "paper_size": "a4",
                "elements": [],
            }),
            content_type="application/json",
        )
        self.assertEqual(post_resp.status_code, 200)
        self.assertEqual(post_resp.json()["template_id"], priv.id)
        priv.refresh_from_db()
        self.assertEqual(priv.name, "Priv Est 17 Updated")

    def test_new_template_creation_repeated_save_and_preview_rendering(self):
        import json
        from datetime import timedelta
        from django.utils import timezone
        from billing.models import FeatureRegistry, Plan, PlanFeature, PlanPermissions, Subscription
        from billing.services import sync_feature_registry
        from printer_config.models import PrintDocumentType, PrintTemplate

        User = get_user_model()
        plan = Plan.objects.create(name="Designer Pro 14.18", price=999)
        PlanPermissions.objects.get_or_create(plan=plan)
        sync_feature_registry()
        for feat in FeatureRegistry.objects.all():
            PlanFeature.objects.update_or_create(plan=plan, feature=feat, defaults={"is_enabled": True})

        u1 = User.objects.create_user(username="des18_u1", email="des18_u1@example.com", password="StrongPassword!1")
        now = timezone.now()
        Subscription.objects.create(user=u1, plan=plan, status="active", start_date=now, end_date=now + timedelta(days=30))

        c1 = Client()
        c1.force_login(u1)
        payload = {
            "category": PrintDocumentType.ESTIMATE,
            "name": "New Est 14.18",
            "html_template": "<div class='custom-1418'>CUSTOM 1418 HTML</div>",
            "paper_size": "a4",
            "elements": [],
        }
        r1 = c1.post("/settings/document-templates/designer/", data=json.dumps(payload), content_type="application/json")
        self.assertEqual(r1.status_code, 200)
        new_id = r1.json()["template_id"]

        # Repeated save updates same record (no duplicate)
        r2 = c1.post("/settings/document-templates/designer/", data=json.dumps(payload), content_type="application/json")
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(r2.json()["template_id"], new_id)

        # Preview renders exact saved HTML
        prev = c1.get(f"/settings/document-templates/?preview=1&document_type={PrintDocumentType.ESTIMATE}&template_id={new_id}")
        self.assertEqual(prev.status_code, 200)
        self.assertIn("CUSTOM 1418 HTML", prev.content.decode("utf-8"))

    def test_category_specific_preview_numbers_and_no_invoice_leakage(self):
        from datetime import timedelta
        from django.utils import timezone
        from billing.models import FeatureRegistry, Plan, PlanFeature, PlanPermissions, Subscription
        from billing.services import sync_feature_registry
        from printer_config.models import PrintDocumentType, PrintTemplate

        User = get_user_model()
        plan = Plan.objects.create(name="Preview Iso 14.20", price=999)
        PlanPermissions.objects.get_or_create(plan=plan)
        sync_feature_registry()
        for feat in FeatureRegistry.objects.all():
            PlanFeature.objects.update_or_create(plan=plan, feature=feat, defaults={"is_enabled": True})

        u1 = User.objects.create_user(username="prev20_u1", email="prev20_u1@example.com", password="StrongPassword!1")
        now = timezone.now()
        Subscription.objects.create(user=u1, plan=plan, status="active", start_date=now, end_date=now + timedelta(days=30))

        est_tpl = PrintTemplate.objects.create(
            name="Est 20",
            slug="est-20-preview",
            document_type=PrintDocumentType.ESTIMATE,
            html_template="<div>EST-MARKER {{ document_number }} {{ total_amount }}</div>",
            is_active=True,
        )
        c1 = Client()
        c1.force_login(u1)
        r_est = c1.get(f"/settings/document-templates/?preview=1&document_type={PrintDocumentType.ESTIMATE}&template_id={est_tpl.id}")
        self.assertEqual(r_est.status_code, 200)
        body = r_est.content.decode("utf-8")
        self.assertIn("EST-MARKER", body)
        self.assertIn("EST-DEMO-001", body)
        self.assertIn("15,400.00", body)

    def test_saved_markers_across_invoice_receipt_estimate_render_pipeline(self):
        import json
        from datetime import timedelta
        from django.utils import timezone
        from billing.models import FeatureRegistry, Plan, PlanFeature, PlanPermissions, Subscription
        from billing.services import sync_feature_registry
        from printer_config.models import PrintDocumentType, PrintTemplate
        from printer_config.services.document_resolver import (
            DocumentContextBuilder,
            DocumentTemplateRenderer,
            DocumentTemplateResolver,
        )

        User = get_user_model()
        plan = Plan.objects.create(name="Proof 14.21", price=999)
        PlanPermissions.objects.get_or_create(plan=plan)
        sync_feature_registry()
        for feat in FeatureRegistry.objects.all():
            PlanFeature.objects.update_or_create(plan=plan, feature=feat, defaults={"is_enabled": True})

        u1 = User.objects.create_user(username="proof21_u1", email="proof21_u1@example.com", password="StrongPassword!1")
        now = timezone.now()
        Subscription.objects.create(user=u1, plan=plan, status="active", start_date=now, end_date=now + timedelta(days=30))

        c1 = Client()
        c1.force_login(u1)

        cases = [
            (PrintDocumentType.INVOICE, "BILLENTRA-INVOICE-EDIT-1421", "#1E3A8A"),
            (PrintDocumentType.RECEIPT, "BILLENTRA-RECEIPT-EDIT-1421", "#0F766E"),
            (PrintDocumentType.ESTIMATE, "BILLENTRA-ESTIMATE-EDIT-1421", "#7C3AED"),
        ]
        saved_ids = {}
        for cat, marker, color in cases:
            resp = c1.post(
                "/settings/document-templates/designer/",
                data=json.dumps({
                    "category": cat,
                    "name": f"Proof {cat}",
                    "html_template": f"<div style='color:{color}'>{marker}</div>",
                    "paper_size": "a4",
                    "elements": [],
                }),
                content_type="application/json",
            )
            self.assertEqual(resp.status_code, 200)
            saved_ids[cat] = resp.json()["template_id"]

        for cat, marker, color in cases:
            resolved = DocumentTemplateResolver.resolve(document_category=cat, user=u1)
            self.assertEqual(resolved.id, saved_ids[cat])
            prev = c1.get(f"/settings/document-templates/?preview=1&document_type={cat}")
            self.assertEqual(prev.status_code, 200)
            body = prev.content.decode("utf-8")
            self.assertIn(marker, body)
            for other_cat, other_marker, _ in cases:
                if other_cat != cat:
                    self.assertNotIn(other_marker, body)
            ctx = DocumentContextBuilder.build(document_category=cat, extra={"document_title": cat})
            rendered = DocumentTemplateRenderer.render(template_obj=resolved, fallback_template="printer/retail_invoice.html", context=ctx)
            self.assertIn(marker, rendered)

    def test_designer_save_when_user_has_multiple_templates_for_category(self):
        import json
        from datetime import timedelta
        from django.utils import timezone
        from billing.models import FeatureRegistry, Plan, PlanFeature, PlanPermissions, Subscription
        from billing.services import sync_feature_registry
        from printer_config.models import PrintDocumentType, PrintTemplate, UserPrintTemplate

        User = get_user_model()
        plan = Plan.objects.create(name="MultiTpl 14.23", price=999)
        PlanPermissions.objects.get_or_create(plan=plan)
        sync_feature_registry()
        for feat in FeatureRegistry.objects.all():
            PlanFeature.objects.update_or_create(plan=plan, feature=feat, defaults={"is_enabled": True})

        u1 = User.objects.create_user(username="multi23_u1", email="multi23_u1@example.com", password="StrongPassword!1")
        now = timezone.now()
        Subscription.objects.create(user=u1, plan=plan, status="active", start_date=now, end_date=now + timedelta(days=30))

        t1 = PrintTemplate.objects.create(name="M1", slug="m1-23", document_type=PrintDocumentType.INVOICE, html_template="<div>1</div>", is_active=True)
        t2 = PrintTemplate.objects.create(name="M2", slug="m2-23", document_type=PrintDocumentType.INVOICE, html_template="<div>2</div>", is_active=True)
        UserPrintTemplate.objects.create(user=u1, document_type=PrintDocumentType.INVOICE, template=t1, is_default=False)
        UserPrintTemplate.objects.create(user=u1, document_type=PrintDocumentType.INVOICE, template=t2, is_default=True)

        c1 = Client()
        c1.force_login(u1)
        resp = c1.post(
            "/settings/template-designer/",
            data=json.dumps({
                "category": PrintDocumentType.INVOICE,
                "name": "M3 Updated",
                "html_template": "<div>3</div>",
                "paper_size": "a4",
                "elements": [],
            }),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json().get("ok"))

    def test_invoice_print_uses_saved_template_and_live_data(self):
        from decimal import Decimal
        from commerce.models import Invoice, Order, OrderItem, Party, Product
        from printer_config.models import PrintDocumentType, PrintTemplate, UserPrintTemplate

        User = get_user_model()
        u1 = User.objects.create_user(username="inv1428_u1", email="inv1428_u1@example.com", password="StrongPassword!1")

        tpl = PrintTemplate.objects.create(
            name="Classic Invoice 1428",
            slug="classic-invoice-1428",
            document_type=PrintDocumentType.INVOICE,
            html_template=(
                "<html><body>"
                "<div>BILLENTRA-CLASSIC-1428</div>"
                "<div>{{ invoice.number }}</div>"
                "{% for item in items %}<span>{{ item.product.name }}</span>{% endfor %}"
                "</body></html>"
            ),
            is_active=True,
        )
        UserPrintTemplate.objects.create(
            user=u1,
            document_type=PrintDocumentType.INVOICE,
            template=tpl,
            is_default=True,
        )

        party = Party.objects.create(owner=u1, name="Test Party 1428")
        product = Product.objects.create(owner=u1, name="Widget Alpha", price=Decimal("100.00"))
        order = Order.objects.create(owner=u1, party=party)
        OrderItem.objects.create(order=order, product=product, qty=2, price=Decimal("100.00"))
        invoice = Invoice.objects.create(order=order, number="INV-1428-A")

        c1 = Client()
        c1.force_login(u1)

        resp1 = c1.get(f"/commerce/invoices/{invoice.id}/print/")
        self.assertEqual(resp1.status_code, 200)
        html1 = resp1.content.decode("utf-8")
        self.assertIn("BILLENTRA-CLASSIC-1428", html1)
        self.assertIn("INV-1428-A", html1)
        self.assertIn("Widget Alpha", html1)

        invoice.number = "INV-1428-B"
        invoice.save()
        product.name = "Widget Beta"
        product.save()

        resp2 = c1.get(f"/commerce/invoices/{invoice.id}/print/")
        self.assertEqual(resp2.status_code, 200)
        html2 = resp2.content.decode("utf-8")
        self.assertIn("BILLENTRA-CLASSIC-1428", html2)
        self.assertIn("INV-1428-B", html2)
        self.assertIn("Widget Beta", html2)
        self.assertNotIn("INV-1428-A", html2)
        self.assertNotIn("Widget Alpha", html2)
