from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase

from content_studio.models import DesignElement, DesignPage, DesignProject
from printer_config.canvas_adapter import CanvasRenderError, CanvasToPrintAdapter
from printer_config.models import PrintDocumentType, PrintPaperSize, PrintTemplate, UserPrintTemplate
from printer_config.serializers import PrintTemplateSerializer
from printer_config.services.template_renderer import render_template_payload

User = get_user_model()


class CanvasAdapterTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="ca_owner", email="ca@example.com", password="pw", is_superuser=True, is_staff=True)
        self.project = DesignProject.objects.create(owner=self.owner, title="Invoice Canvas", width=800, height=1100)
        self.page1 = DesignPage.objects.create(project=self.project, name="Page 1", width=800, height=1100, order=0)
        DesignElement.objects.create(
            project=self.project,
            element_type="text",
            x=20,
            y=20,
            width=300,
            height=40,
            content="Company: {{company.name}} | Inv: {{document.number}}",
        )
        DesignElement.objects.create(
            project=self.project,
            element_type="text",
            x=20,
            y=100,
            width=700,
            height=300,
            content="{{items}}",
        )

    def test_legacy_template_without_design_project_unchanged(self):
        tpl = PrintTemplate.objects.create(
            name="Legacy Inv",
            slug="legacy-inv-ca",
            document_type=PrintDocumentType.INVOICE,
            html_template="<div>{{ document.number }}</div>",
        )
        res = render_template_payload(
            document_type=PrintDocumentType.INVOICE,
            context={"document": {"number": "INV-100"}},
            template_obj=tpl,
        )
        self.assertIn("INV-100", res["html"])

    def test_canvas_linked_template_renders_placeholders_items_and_indic(self):
        tpl = PrintTemplate.objects.create(
            name="Canvas Inv",
            slug="canvas-inv-ca",
            document_type=PrintDocumentType.INVOICE,
            html_template="<div>fallback</div>",
            design_project=self.project,
            placeholder_whitelist=["company.name", "document.number"],
            paper_size=PrintPaperSize.A4,
        )
        ctx = {
            "company": {"name": "जयेश ट्रेडर्स"},
            "document": {"number": "INV-202"},
            "items": [{"name": "Widget", "qty": "2", "rate": "50.00", "amount": "100.00"}],
        }
        res = render_template_payload(
            document_type=PrintDocumentType.INVOICE,
            context=ctx,
            template_obj=tpl,
        )
        self.assertIn("जयेश ट्रेडर्स", res["html"])
        self.assertIn("INV-202", res["html"])
        self.assertIn("Widget", res["html"])
        self.assertIn("210.00mm 297.00mm", res["css"])

    def test_empty_canvas_raises_controlled_error_and_set_null_on_delete(self):
        empty_proj = DesignProject.objects.create(owner=self.owner, title="Empty")
        tpl = PrintTemplate.objects.create(
            name="Empty Canvas",
            slug="empty-canvas-ca",
            document_type=PrintDocumentType.INVOICE,
            html_template="<div>fallback</div>",
            design_project=empty_proj,
        )
        with self.assertRaises(CanvasRenderError):
            CanvasToPrintAdapter(tpl).render_html({})

        empty_proj.delete()
        tpl.refresh_from_db()
        self.assertIsNone(tpl.design_project)

    def test_serializer_blocks_cross_tenant_design_project_link(self):
        other = User.objects.create_user(username="ca_other", email="ca_other@example.com", password="pw")
        rf = RequestFactory()
        req = rf.post("/api/v1/printers/templates/")
        req.user = other
        ser = PrintTemplateSerializer(
            data={
                "name": "Cross Tenant",
                "slug": "cross-tenant-ca",
                "document_type": PrintDocumentType.INVOICE,
                "html_template": "<div>x</div>",
                "design_project": self.project.id,
            },
            context={"request": req},
        )
        self.assertFalse(ser.is_valid())
        self.assertIn("design_project", ser.errors)

    def test_template_designer_view_design_projects_and_secure_linking(self):
        from django.urls import reverse
        other = User.objects.create_user(username="ca_other_ui", email="ca_other_ui@example.com", password="pw")
        tpl = PrintTemplate.objects.create(
            name="UI Link Tpl",
            slug="ui-link-tpl-ca",
            document_type=PrintDocumentType.INVOICE,
            html_template="<div>ui</div>",
            created_by=self.owner,
        )
        url = reverse("template_designer_view")

        # Owner lists their DesignProjects
        self.client.force_login(self.owner)
        list_resp = self.client.get(url + "?design_projects=1")
        self.assertEqual(list_resp.status_code, 200)
        self.assertEqual(len(list_resp.json()["projects"]), 1)

        # Owner links their DesignProject
        link_resp = self.client.post(url, {"action": "link_design_project", "template_id": tpl.id, "design_project_id": self.project.id})
        self.assertEqual(link_resp.status_code, 200)
        tpl.refresh_from_db()
        self.assertEqual(tpl.design_project_id, self.project.id)

        # Other user cannot link owner's DesignProject
        self.client.force_login(other)
        deny_resp = self.client.post(url, {"action": "link_design_project", "template_id": tpl.id, "design_project_id": self.project.id})
        self.assertIn(deny_resp.status_code, (302, 403))

        # Visual Canvas tab renders in template_designer.html
        self.client.force_login(self.owner)
        page_resp = self.client.get(url)
        self.assertEqual(page_resp.status_code, 200)
        self.assertIn(b"Visual Canvas (Drag &amp; Drop)", page_resp.content)
        self.assertIn(b"vcDesignProjectSelect", page_resp.content)
        self.assertIn(b"vcPlaceholderChips", page_resp.content)

    def test_document_template_renderer_synchronizes_all_10_categories(self):
        from printer_config.services.document_resolver import DocumentTemplateRenderer
        categories = [
            PrintDocumentType.INVOICE,
            PrintDocumentType.ESTIMATE,
            PrintDocumentType.ORDER_SLIP,
            PrintDocumentType.PAYMENT_RECEIPT,
            PrintDocumentType.PURCHASE_BILL,
            PrintDocumentType.CREDIT_NOTE,
            PrintDocumentType.DEBIT_NOTE,
            PrintDocumentType.DELIVERY_CHALLAN,
            PrintDocumentType.TRANSPORT_RECEIPT,
            PrintDocumentType.RECEIPT,
        ]
        for idx, cat in enumerate(categories, start=1):
            tpl = PrintTemplate.objects.create(
                name=f"Sync {cat}",
                slug=f"sync-{cat}-{idx}",
                document_type=cat,
                html_template="<div>legacy</div>",
                design_project=self.project,
                placeholder_whitelist=["company.name", "document.number"],
            )
            html_out = DocumentTemplateRenderer.render(
                template_obj=tpl,
                fallback_template="commerce/invoice_print.html",
                context={
                    "document_category": cat,
                    "company": {"name": "Sync Co"},
                    "document": {"number": f"DOC-{idx}"},
                    "items": [{"name": "Item", "qty": "1", "rate": "10.00", "amount": "10.00"}],
                },
            )
            self.assertIn("Sync Co", html_out)
            self.assertIn(f"DOC-{idx}", html_out)

    def test_saved_design_edit_reflects_in_html_and_pdf_immediately(self):
        import io
        from xhtml2pdf import pisa
        from printer_config.services.document_resolver import DocumentTemplateRenderer

        tpl = PrintTemplate.objects.create(
            name="Live Sync Inv",
            slug="live-sync-inv-j4",
            document_type=PrintDocumentType.INVOICE,
            html_template="<div>legacy</div>",
            design_project=self.project,
            placeholder_whitelist=["company.name", "document.number"],
            paper_size=PrintPaperSize.A4,
        )
        el = self.project.elements.first()
        el.content = "UPDATED HEADER: {{company.name}} - {{document.number}}"
        el.save()

        html_out = DocumentTemplateRenderer.render(
            template_obj=tpl,
            fallback_template="commerce/invoice_print.html",
            context={
                "document_category": PrintDocumentType.INVOICE,
                "company": {"name": "Billentra Corp"},
                "document": {"number": "INV-J4-999"},
                "items": [{"name": "Item A", "qty": "1", "rate": "100.00", "amount": "100.00"}],
            },
        )
        self.assertIn("UPDATED HEADER: Billentra Corp - INV-J4-999", html_out)

        buf = io.BytesIO()
        pisa.CreatePDF(io.BytesIO(html_out.encode("utf-8")), dest=buf)
        pdf_bytes = buf.getvalue()
        self.assertTrue(pdf_bytes.startswith(b"%PDF-"))
        self.assertGreater(len(pdf_bytes), 500)
