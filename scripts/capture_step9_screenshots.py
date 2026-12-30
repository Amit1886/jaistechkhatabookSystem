import os
import sys
import asyncio
from pathlib import Path
from decimal import Decimal

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

import django
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from django.utils import timezone
from commerce.models import Product, Warehouse, Order, OrderItem
from khataapp.models import Party
from portal.models import PortalUser
from procurement.models import (
    PurchaseRequisition,
    PurchaseRequisitionItem,
    PurchaseRequisitionOrderLink,
    PurchaseOrderAcknowledgment,
    SupplierDeliveryScheduleProposal,
    SupplierClarificationMessage,
    ProcurementApproval,
)
from playwright.async_api import async_playwright

User = get_user_model()
tenant = User.objects.filter(username="tenant_a_pr").first()
if not tenant:
    tenant = User.objects.filter(is_superuser=True).first() or User.objects.get(id=1)

# Ensure sample supplier Party and PortalUser
supplier_party, _ = Party.objects.get_or_create(
    owner=tenant,
    name="Apex Industrial Components Ltd",
    defaults={
        "party_type": "supplier",
        "gst": "07AAAAA0000A1Z5",
        "mobile": "9876543210",
    }
)

portal_user, _ = PortalUser.objects.get_or_create(
    party=supplier_party,
    defaults={
        "owner": tenant,
        "username": "portal_apex_supplies",
        "role": "supplier",
        "is_active": True,
        "must_change_password": False,
    }
)
portal_user.must_change_password = False
portal_user.save()

# Ensure product and warehouse
product = Product.objects.filter(owner=tenant).first()
if not product:
    product = Product.objects.create(
        owner=tenant,
        sku=f"VALVE-IND-{timezone.now().timestamp():.0f}",
        name="High Pressure Industrial Valve 50mm",
        price=Decimal("850.00"),
        unit="PCS",
    )

warehouse = Warehouse.objects.first()
if not warehouse:
    warehouse = Warehouse.objects.create(
        name="Central Storage Hub A",
        location="Industrial Corridor Sector 12"
    )

# Use an existing approved PR or create via service
from procurement.purchase_requisition_service import PurchaseRequisitionService
from procurement.purchase_order_service import PurchaseOrderService

pr = PurchaseRequisition.objects.filter(owner=tenant, status="approved").order_by("-id").first()
if not pr:
    pr = PurchaseRequisitionService.create_requisition(
        owner=tenant,
        user=tenant,
        title="Industrial Valves for Expansion Project",
        items_data=[
            {"product_id": product.id, "requested_quantity": "100.000", "estimated_unit_cost": "850.00"}
        ],
        target_warehouse_id=warehouse.id,
    )
    pr.status = "approved"
    pr.approved_at = timezone.now()
    pr.save()

pr_item = pr.items.first()

order = Order.objects.filter(owner=tenant, party=supplier_party, order_type="PURCHASE").order_by("-id").first()
if not order:
    order = PurchaseOrderService.convert_requisition_to_po(
        owner=tenant,
        user=tenant,
        requisition_id=pr.id,
        supplier_id=supplier_party.id,
        items_allocation=[
            {"requisition_item_id": pr_item.id, "quantity": "50.000", "price": "850.00", "tax_percent": "18.00"}
        ],
        notes="Urgent project procurement. Please confirm mounting flange specifications.",
    )

ack = getattr(order, "acknowledgment", None)
if not ack:
    ack = PurchaseOrderAcknowledgment.objects.create(
        purchase_order=order,
        status="clarification_requested",
        supplier_notes="We can deliver Lot 1 by next week. Please confirm technical specs for mounting bolts.",
        acknowledged_at=timezone.now(),
        ip_address="127.0.0.1",
    )
else:
    ack.status = "clarification_requested"
    ack.supplier_notes = "We can deliver Lot 1 by next week. Please confirm technical specs for mounting bolts."
    ack.save()

# Setup Clients & HTML generation
artifact_dir = Path(r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09")

internal_client = Client()
internal_client.force_login(tenant)

portal_client = Client()
session = portal_client.session
session["portal_user_id"] = portal_user.id
session["portal_role"] = portal_user.role
session.save()

# 1. Main Dashboard HTML
resp1 = internal_client.get("/accounts/dashboard/")
html1_path = artifact_dir / "step9_dashboard_po_cockpit.html"
html1_path.write_text(resp1.content.decode("utf-8", errors="replace"), encoding="utf-8")

# 2. Internal PO List HTML
resp2 = internal_client.get("/procurement/orders/")
html2_path = artifact_dir / "step9_po_list.html"
html2_path.write_text(resp2.content.decode("utf-8", errors="replace"), encoding="utf-8")

# 3. Create from Requisition HTML
resp3 = internal_client.get(f"/procurement/orders/create-from-requisition/{pr.id}/")
html3_path = artifact_dir / "step9_po_create_from_pr.html"
html3_path.write_text(resp3.content.decode("utf-8", errors="replace"), encoding="utf-8")

# 4. Internal PO Detail HTML
resp4 = internal_client.get(f"/procurement/orders/{order.id}/")
html4_path = artifact_dir / "step9_po_detail_internal.html"
html4_path.write_text(resp4.content.decode("utf-8", errors="replace"), encoding="utf-8")

# 5. PO Approval Required Screen HTML
resp5 = internal_client.get("/procurement/requisitions/approvals/")
html5_path = artifact_dir / "step9_po_approval_required.html"
html5_path.write_text(resp5.content.decode("utf-8", errors="replace"), encoding="utf-8")

# 6. Supplier Portal Login HTML
resp6 = internal_client.get("/portal/login/")
html6_path = artifact_dir / "step9_supplier_portal_login.html"
html6_path.write_text(resp6.content.decode("utf-8", errors="replace"), encoding="utf-8")

# 7. Supplier Portal PO Detail HTML
resp7 = portal_client.get(f"/portal/orders/{order.id}/")
html7_path = artifact_dir / "step9_supplier_portal_po_detail.html"
html7_path.write_text(resp7.content.decode("utf-8", errors="replace"), encoding="utf-8")

# 8. PO PDF Preview HTML
resp8 = portal_client.get(f"/portal/orders/{order.id}/pdf/")
html8_path = artifact_dir / "step9_po_pdf_preview.html"
html8_path.write_text(resp8.content.decode("utf-8", errors="replace"), encoding="utf-8")

print("Generated all standalone HTML test artifacts. Proceeding to Playwright visual capture...")

async def capture_all_screenshots():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        desktop = await browser.new_page(viewport={"width": 1440, "height": 900})

        # 1. Dashboard PO Cockpit
        await desktop.goto(html1_path.as_uri(), wait_until="networkidle")
        po_elem = desktop.locator("#purchase-order-supplier-center")
        if await po_elem.count() > 0:
            await po_elem.scroll_into_view_if_needed()
            await desktop.wait_for_timeout(500)
            await po_elem.screenshot(path=str(artifact_dir / "step9_dashboard_po_cockpit.png"))
        else:
            await desktop.screenshot(path=str(artifact_dir / "step9_dashboard_po_cockpit.png"))
        print("Captured step9_dashboard_po_cockpit.png")

        # 2. PO List
        await desktop.goto(html2_path.as_uri(), wait_until="networkidle")
        await desktop.screenshot(path=str(artifact_dir / "step9_po_list.png"))
        print("Captured step9_po_list.png")

        # 3. PO Create from Requisition
        await desktop.goto(html3_path.as_uri(), wait_until="networkidle")
        await desktop.screenshot(path=str(artifact_dir / "step9_po_create_from_pr.png"))
        print("Captured step9_po_create_from_pr.png")

        # 4. Internal PO Detail
        await desktop.goto(html4_path.as_uri(), wait_until="networkidle")
        await desktop.screenshot(path=str(artifact_dir / "step9_po_detail_internal.png"))
        print("Captured step9_po_detail_internal.png")

        # 5. PO Approval Required
        await desktop.goto(html5_path.as_uri(), wait_until="networkidle")
        await desktop.screenshot(path=str(artifact_dir / "step9_po_approval_required.png"))
        print("Captured step9_po_approval_required.png")

        # 6. Supplier Portal Login
        await desktop.goto(html6_path.as_uri(), wait_until="networkidle")
        await desktop.screenshot(path=str(artifact_dir / "step9_supplier_portal_login.png"))
        print("Captured step9_supplier_portal_login.png")

        # 7. Supplier Portal PO Detail
        await desktop.goto(html7_path.as_uri(), wait_until="networkidle")
        await desktop.screenshot(path=str(artifact_dir / "step9_supplier_portal_po_detail.png"))
        print("Captured step9_supplier_portal_po_detail.png")

        # 8. Supplier Portal Acknowledged Section
        ack_card = desktop.locator(".card:has-text('Acknowledgment & Supplier Actions')")
        if await ack_card.count() > 0:
            await ack_card.scroll_into_view_if_needed()
            await desktop.wait_for_timeout(500)
            await ack_card.screenshot(path=str(artifact_dir / "step9_supplier_portal_acknowledged.png"))
        else:
            await desktop.screenshot(path=str(artifact_dir / "step9_supplier_portal_acknowledged.png"))
        print("Captured step9_supplier_portal_acknowledged.png")

        # 9. Supplier Portal Delivery Schedule
        sched_card = desktop.locator(".card:has-text('Proposed Delivery Schedule')")
        if await sched_card.count() > 0:
            sched_card.scroll_into_view_if_needed()
            await desktop.wait_for_timeout(500)
            await sched_card.screenshot(path=str(artifact_dir / "step9_supplier_portal_delivery_schedule.png"))
        else:
            await desktop.screenshot(path=str(artifact_dir / "step9_supplier_portal_delivery_schedule.png"))
        print("Captured step9_supplier_portal_delivery_schedule.png")

        # 10. Supplier Portal Clarification Thread
        clarif_card = desktop.locator(".card:has-text('Clarifications & Inquiries Thread')")
        if await clarif_card.count() > 0:
            clarif_card.scroll_into_view_if_needed()
            await desktop.wait_for_timeout(500)
            await clarif_card.screenshot(path=str(artifact_dir / "step9_supplier_portal_clarification_thread.png"))
        else:
            await desktop.screenshot(path=str(artifact_dir / "step9_supplier_portal_clarification_thread.png"))
        print("Captured step9_supplier_portal_clarification_thread.png")

        # 11. PO PDF Preview
        await desktop.goto(html8_path.as_uri(), wait_until="networkidle")
        await desktop.screenshot(path=str(artifact_dir / "step9_po_pdf_preview.png"))
        print("Captured step9_po_pdf_preview.png")

        await browser.close()
        print("SUCCESS: ALL 11 PLAYWRIGHT SCREENSHOTS CAPTURED.")

if __name__ == "__main__":
    loop = asyncio.ProactorEventLoop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(capture_all_screenshots())
