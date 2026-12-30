from django.contrib.auth import get_user_model
from django.test import TestCase

from content_studio.models import DesignElement, DesignPage, DesignProject
from reports.report_canvas_adapter import ReportContextAdapter

User = get_user_model()


class ReportContextAdapterJ5Tests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="j5_owner", email="j5@example.com", password="pw")
        self.other = User.objects.create_user(username="j5_other", email="j5_other@example.com", password="pw")
        self.project = DesignProject.objects.create(owner=self.owner, title="Report Layout", width=794, height=1123)
        DesignPage.objects.create(project=self.project, name="Page 1", width=794, height=1123, order=0)
        DesignElement.objects.create(project=self.project, element_type="text", x=20, y=20, width=400, height=30, content="{{company.name}} - {{document.number}}")
        DesignElement.objects.create(project=self.project, element_type="text", x=20, y=70, width=700, height=200, content="{{items}}")
        DesignElement.objects.create(project=self.project, element_type="text", x=20, y=300, width=400, height=30, content="Total: {{totals.grand_total}}")

    def test_supported_reports_render_real_context_and_preserve_totals(self):
        categories = [
            "erp-trial-balance",
            "erp-profit-loss",
            "erp-balance-sheet",
            "erp-party-ledger",
            "erp-cash-book",
            "erp-stock-register",
            "erp-stock-movement",
            "erp-gst-summary",
        ]
        for cat in categories:
            adapter = ReportContextAdapter(report_category=cat, design_project=self.project, owner=self.owner)
            html_out, _ = adapter.render_html(
                {
                    "company": {"name": "Billentra ERP"},
                    "report_title": cat.upper(),
                    "date_range": "2026-04-01 to 2026-12-28",
                    "rows": [{"name": "Cash in Hand", "debit": "5000.00", "credit": "0.00", "balance": "5000.00"}],
                    "totals": {"grand_total": "5000.00"},
                }
            )
            self.assertIn("Billentra ERP", html_out)
            self.assertIn("Cash in Hand", html_out)
            self.assertIn("Total: 5000.00", html_out)

    def test_empty_report_and_cross_tenant_denial_and_pending_gst(self):
        adapter = ReportContextAdapter(report_category="erp-trial-balance", design_project=self.project, owner=self.owner)
        html_out, _ = adapter.render_html({"company": {"name": "Billentra ERP"}, "rows": []})
        self.assertIn("No line items", html_out)

        with self.assertRaises(PermissionError):
            ReportContextAdapter(report_category="erp-trial-balance", design_project=self.project, owner=self.other)

        pending = ReportContextAdapter(report_category="erp-gstr1-working", design_project=self.project, owner=self.owner)
        with self.assertRaises(ValueError):
            pending.render_html({})
