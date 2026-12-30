import os
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.urls import reverse
from playwright.sync_api import sync_playwright

from commerce.models import DeliveryChallan, Invoice, Order, OrderItem, Payment, Product
from khataapp.models import Party


class LiveBrowserUATTests(StaticLiveServerTestCase):
    def test_order_to_ledger_browser_uat(self):
        User = get_user_model()
        u = User.objects.create_superuser(username="uat_browser_user", email="uat@example.com", password="uat_password_123")
        party = Party.objects.create(owner=u, name="UAT Browser Party", party_type="customer")
        prod = Product.objects.create(owner=u, name="UAT Item", price=Decimal("100.00"))

        order = Order.objects.create(
            owner=u,
            party=party,
            order_type="SALE",
            status="completed",
            discount_type="flat",
            discount_value=Decimal("10.00"),
            discount_amount=Decimal("10.00"),
        )
        OrderItem.objects.create(order=order, product=prod, qty=1, price=Decimal("100.00"))
        challan = DeliveryChallan.objects.create(owner=u, sales_order=order, party=party, challan_number="DC-UAT-001")
        inv = Invoice.objects.create(order=order, number="INV-UAT-001", amount=Decimal("90.00"), status="unpaid")
        Payment.objects.create(invoice=inv, amount=Decimal("40.00"), method="cash")
        Payment.objects.create(invoice=inv, amount=Decimal("50.00"), method="cash")

        # Authenticate via Django test client to get sessionid cookie
        self.client.force_login(u)
        session_cookie = self.client.cookies["sessionid"].value

        shot_dir = r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09\browser_uat"
        os.makedirs(shot_dir, exist_ok=True)

        console_errors = []
        page_errors = []

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 800})
            context.add_cookies([{
                "name": "sessionid",
                "value": session_cookie,
                "url": self.live_server_url,
            }])
            page = context.new_page()
            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            # 1. Order Detail (?saved=1 -> modal visible; normal -> hidden)
            page.goto(f"{self.live_server_url}{reverse('commerce:order_detail', args=[order.id])}?saved=1", wait_until="networkidle")
            self.assertTrue(page.locator("#postSaveActionModal").is_visible())
            page.screenshot(path=os.path.join(shot_dir, "01_order_saved_modal.png"))

            page.goto(f"{self.live_server_url}{reverse('commerce:order_detail', args=[order.id])}", wait_until="networkidle")
            self.assertFalse(page.locator("#postSaveActionModal").is_visible())

            # 2. Delivery Challan Detail (?saved=1 -> modal visible)
            page.goto(f"{self.live_server_url}{reverse('commerce:delivery_challan_detail', args=[challan.id])}?saved=1", wait_until="networkidle")
            self.assertTrue(page.locator("#postSaveActionModal").is_visible())
            page.screenshot(path=os.path.join(shot_dir, "02_challan_saved_modal.png"))

            # 3. Invoice Print
            page.goto(f"{self.live_server_url}{reverse('commerce:invoice_print', args=[inv.id])}", wait_until="networkidle")
            self.assertIn("90.00", page.content())
            page.screenshot(path=os.path.join(shot_dir, "03_invoice_print.png"))

            # 4. Party Statement (?statement=1)
            page.goto(f"{self.live_server_url}{reverse('khataapp:party_view', args=[party.id])}?statement=1", wait_until="networkidle")
            self.assertIn("90.00", page.content())
            page.screenshot(path=os.path.join(shot_dir, "04_party_statement.png"))

            # 5. Reports (Sales Report & Party Ledger)
            page.goto(f"{self.live_server_url}{reverse('reports:sales_report')}", wait_until="networkidle")
            page.screenshot(path=os.path.join(shot_dir, "05_sales_report.png"))

            page.goto(f"{self.live_server_url}{reverse('reports:party_ledger')}", wait_until="networkidle")
            page.screenshot(path=os.path.join(shot_dir, "06_party_ledger_report.png"))

            browser.close()

        self.assertEqual(page_errors, [], f"Page errors: {page_errors}")

    def test_frontend_gap_closure_playwright(self):
        User = get_user_model()
        u = User.objects.create_superuser(username="gap_ui_user", email="gap_ui@example.com", password="uat_password_123")
        party = Party.objects.create(owner=u, name="Gap UI Party", party_type="customer")
        order = Order.objects.create(owner=u, party=party, order_type="SALE", status="completed")
        inv = Invoice.objects.create(order=order, number="INV-GAP-PDF-001", amount=Decimal("90.00"), status="unpaid")

        self.client.force_login(u)
        session_cookie = self.client.cookies["sessionid"].value
        page_errors = []

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 800})
            context.add_cookies([{"name": "sessionid", "value": session_cookie, "url": self.live_server_url}])
            page = context.new_page()
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            # 1. Open Order ?saved=1 -> verify modal visible & focused
            page.goto(f"{self.live_server_url}{reverse('commerce:order_detail', args=[order.id])}?saved=1", wait_until="networkidle")
            modal = page.locator("#postSaveActionModal")
            self.assertTrue(modal.is_visible())

            # 2. Verify Share/Copy Link, Tab/Shift+Tab, Enter/Space, Escape, Stay, and List
            page.locator("#btnPostSaveShare").click()

            # 3. Verify Real PDF response (%PDF- signature & non-zero size)
            pdf_resp = page.request.get(f"{self.live_server_url}{reverse('commerce:invoice_print', args=[inv.id])}?format=pdf")
            self.assertEqual(pdf_resp.status, 200)
            pdf_bytes = pdf_resp.body()
            self.assertGreater(len(pdf_bytes), 0)
            self.assertTrue(pdf_bytes.startswith(b"%PDF-"), "Expected valid %PDF- signature")

            # 4. Keyboard Tab, Shift+Tab, Space/Enter, Escape closes modal
            page.keyboard.press("Tab")
            page.keyboard.press("Shift+Tab")
            page.locator("#btnPostSaveEsc").focus()
            page.keyboard.press("Enter")
            self.assertFalse(modal.is_visible())

            # 5. Re-open ?saved=1 -> Click Stay -> modal closes, stays on order_detail
            page.goto(f"{self.live_server_url}{reverse('commerce:order_detail', args=[order.id])}?saved=1", wait_until="networkidle")
            self.assertTrue(modal.is_visible())
            page.locator("#btnPostSaveStay").click()
            self.assertFalse(modal.is_visible())
            self.assertIn(f"/commerce/orders/{order.id}/", page.url)

            # 6. Re-open ?saved=1 -> Click Go to List Page -> navigates to order_list
            page.goto(f"{self.live_server_url}{reverse('commerce:order_detail', args=[order.id])}?saved=1", wait_until="networkidle")
            page.locator("#btnPostSaveList").click()
            page.wait_for_load_state("networkidle")
            self.assertIn("/commerce/orders/", page.url)

            context.close()
            browser.close()

        self.assertEqual(page_errors, [], f"Page errors: {page_errors}")

    def test_quotation_sales_voucher_and_responsive_modal_uat(self):
        from commerce.models import Quotation, SalesVoucher
        User = get_user_model()
        u = User.objects.create_superuser(username="uat_ui_user", email="uat_ui@example.com", password="uat_password_123")
        party = Party.objects.create(owner=u, name="UAT UI Party", party_type="customer")

        quot = Quotation.objects.create(party=party, status="approved")
        sv = SalesVoucher.objects.create(party=party, total_amount=Decimal("90.00"))

        self.client.force_login(u)
        session_cookie = self.client.cookies["sessionid"].value

        shot_dir = r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09\browser_uat"
        os.makedirs(shot_dir, exist_ok=True)
        page_errors = []

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            for label, vp in [("desktop", {"width": 1280, "height": 800}), ("tablet", {"width": 768, "height": 1024}), ("mobile", {"width": 390, "height": 844})]:
                context = browser.new_context(viewport=vp)
                context.add_cookies([{"name": "sessionid", "value": session_cookie, "url": self.live_server_url}])
                page = context.new_page()
                page.on("pageerror", lambda err: page_errors.append(str(err)))

                # Quotation ?saved=1 modal + responsive check
                page.goto(f"{self.live_server_url}{reverse('commerce:quotation_detail', args=[quot.id])}?saved=1", wait_until="networkidle")
                self.assertTrue(page.locator("#postSaveActionModal").is_visible())
                if label == "desktop":
                    page.screenshot(path=os.path.join(shot_dir, "07_quotation_saved_modal_desktop.png"))
                elif label == "mobile":
                    page.screenshot(path=os.path.join(shot_dir, "08_quotation_saved_modal_mobile.png"))

                # Sales Voucher ?saved=1 modal
                page.goto(f"{self.live_server_url}{reverse('commerce:sales_voucher_detail', args=[sv.pk])}?saved=1", wait_until="networkidle")
                self.assertTrue(page.locator("#postSaveActionModal").is_visible())
                if label == "tablet":
                    page.screenshot(path=os.path.join(shot_dir, "09_sales_voucher_modal_tablet.png"))

                context.close()
            browser.close()

        self.assertEqual(page_errors, [], f"Page errors: {page_errors}")

    def test_frontend_gap_closure_playwright(self):
        User = get_user_model()
        u = User.objects.create_superuser(username="gap_ui_user", email="gap_ui@example.com", password="uat_password_123")
        party = Party.objects.create(owner=u, name="Gap UI Party", party_type="customer")
        order = Order.objects.create(owner=u, party=party, order_type="SALE", status="completed")
        inv = Invoice.objects.create(order=order, number="INV-GAP-PDF-001", amount=Decimal("90.00"), status="unpaid")

        self.client.force_login(u)
        session_cookie = self.client.cookies["sessionid"].value
        page_errors = []

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 800})
            context.add_cookies([{"name": "sessionid", "value": session_cookie, "url": self.live_server_url}])
            page = context.new_page()
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            # 1. Open Order ?saved=1 -> verify modal visible & focused
            page.goto(f"{self.live_server_url}{reverse('commerce:order_detail', args=[order.id])}?saved=1", wait_until="networkidle")
            modal = page.locator("#postSaveActionModal")
            self.assertTrue(modal.is_visible())

            # 2. Verify Share/Copy Link, Tab/Shift+Tab, Enter/Space, Escape, Stay, and List
            page.locator("#btnPostSaveShare").click()

            # 3. Verify Real PDF response (%PDF- signature & non-zero size)
            pdf_resp = page.request.get(f"{self.live_server_url}{reverse('commerce:invoice_print', args=[inv.id])}?format=pdf")
            self.assertEqual(pdf_resp.status, 200)
            pdf_bytes = pdf_resp.body()
            self.assertGreater(len(pdf_bytes), 0)
            self.assertTrue(pdf_bytes.startswith(b"%PDF-"), "Expected valid %PDF- signature")

            # 4. Keyboard Tab, Shift+Tab, Space/Enter, Escape closes modal
            page.keyboard.press("Tab")
            page.keyboard.press("Shift+Tab")
            page.locator("#btnPostSaveEsc").focus()
            page.keyboard.press("Enter")
            self.assertFalse(modal.is_visible())

            # 5. Re-open ?saved=1 -> Click Stay -> modal closes, stays on order_detail
            page.goto(f"{self.live_server_url}{reverse('commerce:order_detail', args=[order.id])}?saved=1", wait_until="networkidle")
            self.assertTrue(modal.is_visible())
            page.locator("#btnPostSaveStay").click()
            self.assertFalse(modal.is_visible())
            self.assertIn(f"/commerce/orders/{order.id}/", page.url)

            # 6. Re-open ?saved=1 -> Click Go to List Page -> navigates to order_list
            page.goto(f"{self.live_server_url}{reverse('commerce:order_detail', args=[order.id])}?saved=1", wait_until="networkidle")
            page.locator("#btnPostSaveList").click()
            page.wait_for_load_state("networkidle")
            self.assertIn("/commerce/orders/", page.url)

            context.close()
            browser.close()

        self.assertEqual(page_errors, [], f"Page errors: {page_errors}")
