"""Single, route-validated sidebar registry for the authenticated ERP."""
from __future__ import annotations

from django import template
from django.urls import NoReverseMatch, reverse

try:
    from billing.services import user_has_feature
except ImportError:
    user_has_feature = None

register = template.Library()

NAVIGATION = (
    ("Accounting", "bi-calculator", (("Transactions", "khataapp:transaction_list", "billing.invoices", "bi-arrow-left-right", False), ("Journal Vouchers", "ledger:journal_voucher_list", "billing.invoices", "bi-journal-text", False), ("Trial Balance", "reports:erp_trial_balance", "reports.advanced", "bi-bar-chart-line", False), ("Profit & Loss", "reports:profit_loss", "reports.advanced", "bi-graph-up-arrow", False))),
    ("Sales & Billing", "bi-receipt", (("Invoice List", "commerce:invoice_list", "billing.invoices", "bi-receipt-cutoff", False), ("Billing History", "billing:billing_history", None, "bi-clock-history", False), ("Payments", "commerce:payment_list", "billing.invoices", "bi-cash-coin", False), ("Sales Orders", "commerce:sales_order_list", "commerce.orders", "bi-bag-check", False), ("Quotations", "commerce:quotation_list", "commerce.orders", "bi-file-earmark-text", False))),
    ("Inventory", "bi-box-seam", (("Products", "commerce:product_list", "commerce.inventory", "bi-box", False), ("Categories", "commerce:add_category", "commerce.inventory", "bi-tags", False), ("Warehouses", "commerce:warehouse_list", "commerce.inventory", "bi-building", False), ("Stock Transfer", "ledger:stock_transfer_list", "inventory.stock_transfer", "bi-arrow-left-right", False), ("Low Stock", "reports:low_stock", "reports.advanced", "bi-exclamation-triangle", False))),
    ("POS", "bi-cash-register", (("POS Billing", "pos-ui", "perm:pos.view_posterminal", "bi-cash-register", False), ("Self Checkout", "selfcheckout:kiosk", "perm:selfcheckout.view_checkoutsession", "bi-upc-scan", False))),
    ("Customers & Parties", "bi-people", (("Parties", "khataapp:party_list", "commerce.suppliers", "bi-people", False), ("Customers", "khataapp:party_list?type=customer", "commerce.suppliers", "bi-person-lines-fill", False), ("Suppliers", "khataapp:party_list?type=supplier", "commerce.suppliers", "bi-truck", False), ("Customer Portal", "portal:manage_customers", "portal.customer", "bi-person-workspace", False))),
    ("CRM", "bi-people", (("CRM Dashboard", "crm:dashboard", None, "bi-speedometer2", False), ("Customers", "crm:customers_list", None, "bi-person-lines-fill", False), ("Deals", "crm:deals", None, "bi-briefcase", False), ("Kanban", "crm:deals_kanban", None, "bi-columns-gap", False), ("Pipelines", "crm:pipeline_list", None, "bi-diagram-3", False), ("Notes", "crm:notes_list", None, "bi-chat-left-text", False), ("Calls", "crm:calls_list", None, "bi-telephone", False), ("Follow-ups", "crm:followups_list", None, "bi-calendar-check", False))),
    ("E-commerce", "bi-shop", (("Vendor Dashboard", "/store/demo/vendor/", "commerce.orders", "bi-shop-window", False), ("Storefront", "/store/demo/", "commerce.orders", "bi-globe2", False))),
    ("Reports & Analytics", "bi-bar-chart-line", (("All Transactions", "reports:all_transactions", "reports.advanced", "bi-list-check", False), ("Cash Book", "reports:cash_book", "reports.advanced", "bi-wallet2", False), ("Sales Report", "reports:sales_report", "reports.advanced", "bi-graph-up", False), ("Purchase Report", "reports:purchase_report", "reports.advanced", "bi-cart-check", False), ("Quotation Report", "reports:quotation_report", "reports.advanced", "bi-file-earmark-text", False), ("Stock Summary", "reports:stock_summary", "reports.advanced", "bi-boxes", False), ("Low Stock", "reports:low_stock", "reports.advanced", "bi-exclamation-triangle", False), ("Party Ledger", "reports:party_ledger", "reports.advanced", "bi-person-vcard", False), ("Outstanding", "reports:outstanding", "reports.advanced", "bi-cash-stack", False), ("Profit & Loss", "reports:profit_loss", "reports.advanced", "bi-graph-up-arrow", False), ("Day Book", "reports:day_book", "reports.advanced", "bi-journal-text", False), ("Trial Balance", "reports:erp_trial_balance", "reports.advanced", "bi-bar-chart-line", False), ("Account Summary", "reports:account_summary", "reports.account_summary", "bi-clipboard-data", False), ("Interest Calculation", "reports:interest_calculation", "reports.interest_calculation", "bi-percent", False), ("Inventory Books", "reports:inventory_books", "reports.inventory_books", "bi-book", False), ("Inventory Summary", "reports:inventory_summary", "reports.inventory_summary", "bi-boxes", False), ("GST Report", "reports:gst_report", "reports.gst_report", "bi-receipt-cutoff", False), ("MIS Report", "reports:mis_report", "reports.mis_report", "bi-file-bar-graph", False), ("Checklist System", "reports:checklist_list", "system.checklist", "bi-check2-square", False), ("Query System", "reports:query_list", "system.query", "bi-question-circle", False), ("Business Analytics", "smart_bi:business_health_dashboard", "reports.advanced", "bi-pie-chart", False))),
    ("AI & Automation", "bi-cpu", (("AI Insights", "ai_insights:dashboard", "ai.insights", "bi-lightbulb", False), ("OCR Invoice Entry", "ai_ocr:dashboard", "ai.ocr", "bi-file-earmark-image", False), ("Automation", "bank_import:import", "automation.bank_import", "bi-magic", False))),
    ("Growth Engine", "bi-megaphone", (("Festival Campaigns", "smart_bi:festival_campaign_list", "reports.advanced", "bi-calendar-event", False), ("Business Analytics", "smart_bi:business_health_dashboard", "reports.advanced", "bi-graph-up-arrow", False))),
    ("Chatbot", "bi-chat-square-dots", (("Conversation Flows", "chatbot_flow_list", None, "bi-diagram-3", True),)),
    ("Field Agent", "bi-person-badge", (("Agents", "khataapp:field_agent_list", "perm:khataapp.view_fieldagent", "bi-people", False),)), 
    ("Communication", "bi-chat-dots", (("WhatsApp", "whatsapp:dashboard", "ai.whatsapp", "bi-whatsapp", False), ("SMS", "sms_center:dashboard", None, "bi-chat-text", False), ("Voice", "voice:dashboard", "ai.voice", "bi-mic", False))),    ("Workspace", "bi-grid-1x2", (("Digital Cards", "digital_card:card_list", None, "bi-person-vcard", False), ("Content Studio", "content_studio:dashboard", None, "bi-palette", False), ("Settings", "core_settings:dashboard", "settings.advanced", "bi-gear", False))),
    ("Admin & Management", "bi-shield-lock", (("Enterprise Control Center", "enterprise_control_center:dashboard_hub", None, "bi-speedometer2", True), ("Enterprise APIs", "enterprise_control:enterprise-dashboard-api", None, "bi-braces", True))),
)

def _allowed(user, feature, staff_only):
    privileged = bool(getattr(user, "is_staff", False) or getattr(user, "is_superuser", False))
    if staff_only:
        return privileged
    if feature and feature.startswith("perm:"):
        return bool(user and user.has_perm(feature[5:]))
    if privileged or not feature or user_has_feature is None:
        return True
    try:
        return bool(user_has_feature(user, feature))
    except Exception:
        return False

@register.simple_tag(takes_context=True)
def enterprise_navigation(context):
    request = context.get("request")
    user = getattr(request, "user", None)
    current_path = getattr(request, "path", "")
    categories = []
    for label, icon, children in NAVIGATION:
        items = []
        for item_label, target, feature, item_icon, staff_only in children:
            if not _allowed(user, feature, staff_only):
                continue
            route, _, query = target.partition("?")
            try:
                url = route if route.startswith("/") else reverse(route)
            except NoReverseMatch:
                continue
            if query:
                url = f"{url}?{query}"
            items.append({"label": item_label, "url": url, "icon": item_icon, "active": current_path == url.split("?", 1)[0]})
        if items:
            categories.append({"label": label, "icon": icon, "items": items, "active": any(item["active"] for item in items)})
    return categories


