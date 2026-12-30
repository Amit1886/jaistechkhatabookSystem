import io
import openpyxl
from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from django.urls import reverse

from commerce.models import Order, Product
from khataapp.models import Party


class UniversalExportTests24829(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner_a = User.objects.create_superuser(
            username="export_owner_a_24829",
            email="expa24829@example.com",
            password="Password123!",
        )
        self.owner_b = User.objects.create_superuser(
            username="export_owner_b_24829",
            email="expb24829@example.com",
            password="Password123!",
        )
        self.party_a = Party.objects.create(owner=self.owner_a, name="=CMD|calc")
        self.order_a = Order.objects.create(
            owner=self.owner_a,
            party=self.party_a,
            order_type="sale",
            invoice_number="INV-EXP-24829",
            status="confirmed",
        )
        self.quote_a = Order.objects.create(
            owner=self.owner_a,
            party=self.party_a,
            order_type="quotation",
            invoice_number="QT-EXP-24829",
            status="draft",
        )
        self.prod_a = Product.objects.create(
            owner=self.owner_a,
            name="Widget 24829",
            price=150,
            stock=12,
        )
        self.client_a = Client()
        self.client_a.force_login(self.owner_a)
        self.client_b = Client()
        self.client_b.force_login(self.owner_b)

    def test_all_commerce_csv_and_xlsx_exports_with_isolation_and_formula_safety(self):
        endpoints = [
            ("commerce:orders_export_csv", "commerce:orders_export_xlsx", "INV-EXP-24829"),
            ("commerce:quotations_export_csv", "commerce:quotations_export_xlsx", "QT-EXP-24829"),
            ("commerce:invoices_export_csv", "commerce:invoices_export_xlsx", None),
            ("commerce:payments_export_csv", "commerce:payments_export_xlsx", None),
            ("commerce:inventory_export_csv", "commerce:inventory_export_xlsx", "Widget 24829"),
        ]
        for csv_name, xlsx_name, expected_marker in endpoints:
            r_csv = self.client_a.get(reverse(csv_name))
            self.assertEqual(r_csv.status_code, 200)
            self.assertIn("text/csv", r_csv["Content-Type"])
            body = r_csv.content.decode("utf-8")
            if expected_marker:
                self.assertIn(expected_marker, body)
            if csv_name in ("commerce:orders_export_csv", "commerce:quotations_export_csv"):
                self.assertIn("'=CMD|calc", body)

            # Tenant B must not see Tenant A's data
            r_csv_b = self.client_b.get(reverse(csv_name))
            self.assertEqual(r_csv_b.status_code, 200)
            if expected_marker:
                self.assertNotIn(expected_marker, r_csv_b.content.decode("utf-8"))

            r_xlsx = self.client_a.get(reverse(xlsx_name))
            self.assertEqual(r_xlsx.status_code, 200)
            self.assertIn("spreadsheetml.sheet", r_xlsx["Content-Type"])
            wb = openpyxl.load_workbook(io.BytesIO(r_xlsx.content))
            self.assertGreaterEqual(len(wb.sheetnames), 1)
            if xlsx_name == "commerce:inventory_export_xlsx":
                ws = wb["Inventory"]
                self.assertEqual(ws.freeze_panes, "A2")
                self.assertEqual(ws.cell(row=2, column=4).value, 12)
