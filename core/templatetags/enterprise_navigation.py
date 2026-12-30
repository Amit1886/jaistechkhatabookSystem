"""Single, route-validated sidebar registry for the authenticated ERP."""
from __future__ import annotations

from django import template
from django.urls import NoReverseMatch, reverse
from django.utils.translation import gettext as gettext_trans

from core.access_policy import evaluate_page_access

register = template.Library()

NAVIGATION = (
    ("Company", "bi-buildings", (
        ("Company Overview", "company:overview", None, "bi-speedometer2", False),
        ("Company Profile", "company:profile", None, "bi-building-gear", False),
        ("Company Settings", "core_settings:dashboard", "settings.advanced", "bi-sliders", False),
        ("Payment Gateways", "company:payment_gateways", None, "bi-credit-card-2-front", False),
        ("Payment Operations", "company:payment_operations", None, "bi-activity", False),
        ("Branches", "company:branches", None, "bi-geo-alt", False),
        ("Company Users", "company:users", None, "bi-people", False),
        ("Roles & Permissions", "company:roles", None, "bi-shield-check", False),
        ("Communication Center", "company:communication", None, "bi-chat-dots-fill", False),
        ("Company Reports", "company:reports", None, "bi-file-earmark-bar-graph", False),
        ("Subscription & Entitlements", "company:subscriptions", None, "bi-award", False),
    )),
    ("Connected Banking", "bi-bank", (
        ("Banking Dashboard", "bank_import:connected_dashboard", None, "bi-speedometer2", False),
        ("Connected Accounts", "bank_import:bank_accounts_list", None, "bi-credit-card", False),
        ("Connect New Bank", "bank_import:connect_bank_wizard", None, "bi-plus-circle", False),
        ("Import Statement", "bank_import:import", None, "bi-file-earmark-arrow-up", False),
        ("Consolidated Transactions", "bank_import:consolidated_transactions", None, "bi-list-columns-reverse", False),
        ("Bank Reconciliation", "bank_import:bank_reconciliation", None, "bi-check2-all", False),
        ("Bank Book", "reports:bank_book", None, "bi-journal-bookmark", False),
        ("Cash Book", "reports:cash_book", None, "bi-wallet2", False),
        ("Gateway Reconciliation", "bank_import:gateway_reconciliation", None, "bi-credit-card-2-front", False),
        ("Opening Balances", "bank_import:bank_opening_balances", None, "bi-shield-check", False),
        ("Sync History", "bank_import:bank_sync_history", None, "bi-arrow-repeat", False),
        ("Financial Close", "ledger:financial_close_dashboard", None, "bi-lock", False),
    )),
    ("Accounting", "bi-calculator", (("Transactions", "khataapp:transaction_list", "billing.invoices", "bi-arrow-left-right", False), ("Journal Vouchers", "ledger:journal_voucher_list", "billing.invoices", "bi-journal-text", False), ("Trial Balance", "reports:erp_trial_balance", "reports.advanced", "bi-bar-chart-line", False), ("Profit & Loss", "reports:profit_loss", "reports.advanced", "bi-graph-up-arrow", False))),
    ("Sales & Billing", "bi-receipt", (
        ("Invoice List", "commerce:invoice_list", "billing.invoices", "bi-receipt-cutoff", False),
        ("Voucher Entry", "commerce:sales_voucher_quick_create", "commerce.orders", "bi-plus-square", False),
        ("Voucher List", "commerce:voucher_list", "commerce.orders", "bi-receipt", False),
        ("Billing History", "billing:billing_history", None, "bi-clock-history", False),
        ("Payments", "commerce:payment_list", "billing.invoices", "bi-cash-coin", False),
        ("Sales Orders", "commerce:sales_order_list", "commerce.orders", "bi-bag-check", False),
        ("Purchase Orders", "commerce:purchase_order_list", "commerce.orders", "bi-cart-check", False),
        ("Quotations", "commerce:quotation_list", "commerce.orders", "bi-file-earmark-text", False),
        ("Credit Notes", "ledger:credit_note_list", "billing.invoices", "bi-journal-minus", False),
        ("Debit Notes", "ledger:debit_note_list", "billing.invoices", "bi-journal-plus", False),
        ("Delivery Challans", "commerce:delivery_challan_list", "commerce.orders", "bi-truck", False),
        ("Transport Receipts", "commerce:transport_receipt_list", "commerce.orders", "bi-truck-flatbed", False),
    )),
    ("Inventory", "bi-box-seam", (("Item", "commerce:product_list", "commerce.inventory", "bi-box", False), ("Item Group", "commerce:add_category", "commerce.inventory", "bi-tags", False), ("Material Centre", "commerce:warehouse_list", "commerce.inventory", "bi-building", False), ("Material Centre Group", "commerce:warehouse_group_list", "commerce.inventory", "bi-diagram-3", False), ("Unit", "commerce:unit_list", "commerce.inventory", "bi-rulers", False), ("Unit Conversion", "commerce:unit_conversion_list", "commerce.inventory", "bi-arrow-left-right", False), ("Stock Transfer", "ledger:stock_transfer_list", "inventory.stock_transfer", "bi-arrow-repeat", False), ("Low Stock", "reports:low_stock", "reports.advanced", "bi-exclamation-triangle", False))),
    ("POS", "bi-cash-register", (("POS Billing", "pos-ui", "perm:pos.view_posterminal", "bi-cash-register", False), ("Self Checkout", "selfcheckout:kiosk", "perm:selfcheckout.view_checkoutsession", "bi-upc-scan", False))),
    ("Customers & Parties", "bi-people", (
        ("Parties", "khataapp:party_list", "commerce.suppliers", "bi-people", False),
        ("Customers", "khataapp:party_list?type=customer", "commerce.suppliers", "bi-person-lines-fill", False),
        ("Customer Portal", "portal:manage_customers", "portal.customer", "bi-person-workspace", False),
    )),
    ("Suppliers & Vendors", "bi-truck", (
        ("Supplier Directory", "procurement:supplier_list", "commerce.suppliers", "bi-person-vcard", False),
        ("Supplier Products", "procurement:supplier_product_mapping", "commerce.suppliers", "bi-diagram-3", False),
        ("RFQs & Quotations", "procurement:rfq_list", "commerce.suppliers", "bi-receipt", False),
        ("Rate Comparison", "procurement:rate_comparison_workspace", "commerce.suppliers", "bi-calculator", False),
        ("Requisitions", "procurement:requisition_list", "commerce.suppliers", "bi-file-earmark-text", False),
        ("Requisition Approvals", "procurement:requisition_approval_inbox", "commerce.suppliers", "bi-check2-circle", False),
        ("Purchase Orders", "procurement:po_list", "commerce.orders", "bi-cart-check", False),
        ("Supplier Portal Access", "portal:manage_suppliers", "commerce.suppliers", "bi-globe", False),
        ("Goods Receipts (GRN)", "procurement:grn_list", "commerce.suppliers", "bi-box-arrow-in-down", False),
        ("Batches & Lots", "procurement:batch_list", "commerce.inventory", "bi-upc-scan", False),
        ("Smart Reorder Rules", "procurement:reorder_rules_list", "commerce.inventory", "bi-sliders", False),
        ("Replenishment Center", "procurement:replenishment_center", "commerce.inventory", "bi-arrow-repeat", False),
        ("Suppliers & Payables", "khataapp:supplier_payables_dashboard", "commerce.suppliers", "bi-wallet2", False),
        ("Supplier Advances", "khataapp:supplier_advances_dashboard", "commerce.suppliers", "bi-cash-stack", False),
        ("Record Payment", "khataapp:supplier_payment_entry", "commerce.suppliers", "bi-plus-circle", False),
        ("Disbursements History", "khataapp:supplier_payment_history", "commerce.suppliers", "bi-cash-coin", False),
        ("Cheque Clearing Desk", "khataapp:cheque_clearing_desk", "commerce.suppliers", "bi-check2-square", False),
        ("Payable Commitments", "khataapp:supplier_commitments", "commerce.suppliers", "bi-calendar-check", False),
    )),
    ("Company & Team", "bi-people-fill", (("Team Directory", "accounts:team_support_workspace", None, "bi-person-vcard", False), ("Internal Chat", "accounts:team_support_workspace?tab=chat", None, "bi-chat-left-text", False))),
    ("CRM", "bi-people", (("CRM Dashboard", "crm:dashboard", None, "bi-speedometer2", False), ("Customers", "crm:customers_list", None, "bi-person-lines-fill", False), ("Deals", "crm:deals_list", None, "bi-briefcase", False), ("Kanban", "crm:deals_kanban", None, "bi-columns-gap", False), ("Pipelines", "crm:pipeline_list", None, "bi-diagram-3", False), ("Notes", "crm:notes_list", None, "bi-chat-left-text", False), ("Calls", "crm:calls_list", None, "bi-telephone", False), ("Follow-ups", "crm:followups_list", None, "bi-calendar-check", False))),
    ("E-commerce", "bi-shop", (("Vendor Dashboard", "/store/demo/vendor/", "commerce.orders", "bi-shop-window", False), ("Storefront", "/store/demo/", "commerce.orders", "bi-globe2", False))),
    ("Reports & Analytics", "bi-bar-chart-line", (("Business Analytics Hub", "analytics:dashboard", "reports.advanced", "bi-speedometer2", False), ("All Transactions", "reports:all_transactions", "reports.advanced", "bi-list-check", False), ("Roj Namcha", "reports:roj_namcha", "reports.advanced", "bi-journal-check", False), ("Bank Book", "reports:bank_book", "reports.advanced", "bi-bank", False), ("Receipt Report", "reports:receipt_report", "reports.advanced", "bi-receipt", False), ("Scheduled Delivery", "reports:scheduled_delivery_list", "reports.advanced", "bi-calendar2-check", False), ("Cash Book", "reports:cash_book", "reports.advanced", "bi-wallet2", False), ("Sales Report", "reports:sales_report", "reports.advanced", "bi-graph-up", False), ("Purchase Report", "reports:purchase_report", "reports.advanced", "bi-cart-check", False), ("Quotation Report", "reports:quotation_report", "reports.advanced", "bi-file-earmark-text", False), ("Stock Summary", "reports:stock_summary", "reports.advanced", "bi-boxes", False), ("Low Stock", "reports:low_stock", "reports.advanced", "bi-exclamation-triangle", False), ("Party Ledger", "reports:party_ledger", "reports.advanced", "bi-person-vcard", False), ("Outstanding", "reports:outstanding", "reports.advanced", "bi-cash-stack", False), ("Profit & Loss", "reports:profit_loss", "reports.advanced", "bi-graph-up-arrow", False), ("Day Book", "reports:day_book", "reports.advanced", "bi-journal-text", False), ("Trial Balance", "reports:erp_trial_balance", "reports.advanced", "bi-bar-chart-line", False), ("Account Summary", "reports:account_summary", "reports.account_summary", "bi-clipboard-data", False), ("Interest Calculation", "reports:interest_calculation", "reports.interest_calculation", "bi-percent", False), ("Inventory Books", "reports:inventory_books", "reports.inventory_books", "bi-book", False), ("Inventory Summary", "reports:inventory_summary", "reports.inventory_summary", "bi-boxes", False), ("GST Report", "reports:gst_report", "reports.gst_report", "bi-receipt-cutoff", False), ("MIS Report", "reports:mis_report", "reports.mis_report", "bi-file-bar-graph", False), ("Checklist System", "reports:checklist_list", "system.checklist", "bi-check2-square", False), ("Query System", "reports:query_list", "system.query", "bi-question-circle", False), ("Business Health", "smart_bi:business_health_dashboard", "reports.advanced", "bi-pie-chart", False))),
    ("AI & Automation", "bi-cpu", (("AI Insights", "ai_insights:dashboard", "ai.insights", "bi-lightbulb", False), ("OCR Invoice Entry", "ai_ocr:dashboard", "ai.ocr", "bi-file-earmark-image", False), ("Automation", "bank_import:import", "automation.bank_import", "bi-magic", False))),
    ("Growth Engine", "bi-megaphone", (("Festival Campaigns", "smart_bi:festival_campaign_list", "reports.advanced", "bi-calendar-event", False), ("Business Analytics", "smart_bi:business_health_dashboard", "reports.advanced", "bi-graph-up-arrow", False))),
    ("Chatbot", "bi-chat-square-dots", (("Conversation Flows", "chatbot_flow_list", None, "bi-diagram-3", True),)),
    ("Field Agent", "bi-person-badge", (("Agents", "khataapp:field_agent_list", "perm:khataapp.view_fieldagent", "bi-people", False),)),
    ("Communication", "bi-chat-dots", (("WhatsApp", "whatsapp:dashboard", "ai.whatsapp", "bi-whatsapp", False), ("WhatsApp Orders Inbox", "commerce:whatsapp_order_inbox", "ai.whatsapp", "bi-inboxes", False), ("SMS", "sms_center:dashboard", None, "bi-chat-text", False), ("Voice", "voice:dashboard", "ai.voice", "bi-mic", False))),
    ("Workspace", "bi-grid-1x2", (("Digital Cards", "digital_card:card_list", None, "bi-person-vcard", False), ("Content Studio", "content_studio:dashboard", None, "bi-palette", False), ("Payment Gateways", "company:payment_gateways", None, "bi-credit-card-2-front", False), ("Settings", "core_settings:dashboard", "settings.advanced", "bi-gear", False), ("Print Settings", "/settings/print-settings/", None, "bi-printer", False), ("Document Templates", "/settings/document-templates/", None, "bi-file-earmark-richtext", False), ("Template Designer", "/settings/template-designer/", None, "bi-brush", False), ("Print Devices", "/settings/print-devices/", None, "bi-hdd-network", False), ("Print Operations", "/settings/print-operations/", None, "bi-activity", False))),
    ("Admin & Management", "bi-shield-lock", (("Enterprise Control Center", "enterprise_control_center:dashboard_hub", None, "bi-speedometer2", True), ("Enterprise APIs", "/api/enterprise/dashboard/", None, "bi-braces", True))),
)


def _allowed(user, feature, staff_only, request=None):
    privileged = bool(getattr(user, "is_staff", False) or getattr(user, "is_superuser", False))
    if staff_only:
        return privileged
    if not feature or privileged:
        return True
    return evaluate_page_access(user, feature, request=request)


@register.simple_tag(takes_context=True)
def enterprise_navigation(context):
    request = context.get("request")
    user = getattr(request, "user", None)
    current_path = getattr(request, "path", "")
    categories = []
    for label, icon, children in NAVIGATION:
        items = []
        for item_label, target, feature, item_icon, staff_only in children:
            if not _allowed(user, feature, staff_only, request=request):
                continue
            route, _, query = target.partition("?")
            try:
                url = route if route.startswith("/") else reverse(route)
            except NoReverseMatch:
                continue
            if query:
                url = f"{url}?{query}"
            items.append({"label": gettext_trans(item_label), "url": url, "icon": item_icon, "active": current_path == url.split("?", 1)[0]})
        if items:
            categories.append({"label": gettext_trans(label), "icon": icon, "items": items, "active": any(item["active"] for item in items)})
    return categories
