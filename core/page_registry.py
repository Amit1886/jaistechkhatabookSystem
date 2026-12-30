"""
Phase 8: Universal Page Registry & Permission-to-UI Architecture.

Central registry defining page identities, required permissions/attributes,
portal types, and approved portal shells.

Architectural principle:
- Permission controls ACCESS (RBAC/APGS + ABAC).
- Page Registry controls PAGE IDENTITY & METADATA.
- Portal Shell controls UI CONSISTENCY (Approved base templates & design system).
"""

from __future__ import annotations

import dataclasses
import logging
from typing import Any, Dict, List, Optional, Set, Tuple

from django.urls import NoReverseMatch, reverse

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Approved Portal Types & Shells
# ---------------------------------------------------------------------------
PORTAL_CORE_ERP = "core_erp"
PORTAL_CUSTOMER_SUPPLIER = "customer_supplier"
PORTAL_ECC = "enterprise_control_center"
PORTAL_VENDOR_STOREFRONT = "vendor_storefront"
PORTAL_CONTENT_STUDIO = "content_studio"
PORTAL_SPECIALIZED = "specialized"  # Fullscreen kiosk, print, thermal receipts

APPROVED_PORTAL_SHELLS: Dict[str, str] = {
    PORTAL_CORE_ERP: "base.html",
    PORTAL_CUSTOMER_SUPPLIER: "portal/base_portal.html",
    PORTAL_ECC: "enterprise_control_center/admin/base.html",
    PORTAL_VENDOR_STOREFRONT: "storefront/vendor_admin_shell.html",
    PORTAL_CONTENT_STUDIO: "content_studio/base.html",
    PORTAL_SPECIALIZED: "core/base_ui.html",
}


# ---------------------------------------------------------------------------
# Approved Localization Quality Gate Statuses (Phase 13D-14)
# ---------------------------------------------------------------------------
LOCALE_STATUS_NOT_AUDITED = "NOT_AUDITED"
LOCALE_STATUS_PARTIALLY_LOCALIZED = "PARTIALLY_LOCALIZED"
LOCALE_STATUS_READY_FOR_BROWSER_TEST = "READY_FOR_BROWSER_TEST"
LOCALE_STATUS_BROWSER_VERIFIED = "BROWSER_VERIFIED"
LOCALE_STATUS_ACCEPTED = "ACCEPTED"
LOCALE_STATUS_BLOCKED = "BLOCKED"

APPROVED_LOCALIZATION_STATUSES = {
    LOCALE_STATUS_NOT_AUDITED,
    LOCALE_STATUS_PARTIALLY_LOCALIZED,
    LOCALE_STATUS_READY_FOR_BROWSER_TEST,
    LOCALE_STATUS_BROWSER_VERIFIED,
    LOCALE_STATUS_ACCEPTED,
    LOCALE_STATUS_BLOCKED,
}


@dataclasses.dataclass(frozen=True)
class PageDefinition:
    page_key: str
    module_key: str
    page_title: str
    url_name: str
    portal_type: str
    required_permission: Optional[str] = None
    required_attributes: Optional[Dict[str, Any]] = None
    navigation_group: Optional[str] = None
    icon: str = "bi-app"
    display_order: int = 100
    design_profile: str = "ds-page"
    is_active: bool = True
    staff_only: bool = False
    supported_actions: Tuple[str, ...] = ("view", "create", "edit", "delete", "export", "print", "approve")
    localization_status: str = LOCALE_STATUS_NOT_AUDITED

    @property
    def base_template(self) -> str:
        return APPROVED_PORTAL_SHELLS.get(self.portal_type, APPROVED_PORTAL_SHELLS[PORTAL_CORE_ERP])


class UniversalPageRegistry:
    """
    In-memory, validated, thread-safe Page Registry.
    """

    def __init__(self) -> None:
        self._registry: Dict[str, PageDefinition] = {}
        self._by_url_name: Dict[str, str] = {}
        self._bootstrapped: bool = False

    def register(self, page: PageDefinition) -> None:
        if page.portal_type not in APPROVED_PORTAL_SHELLS:
            raise ValueError(
                f"Invalid portal_type '{page.portal_type}' for page '{page.page_key}'. "
                f"Must be one of: {list(APPROVED_PORTAL_SHELLS.keys())}"
            )
        self._registry[page.page_key] = page
        if page.url_name:
            self._by_url_name[page.url_name] = page.page_key

    def get(self, page_key: str) -> Optional[PageDefinition]:
        self._ensure_bootstrap()
        return self._registry.get(page_key)

    def get_by_url_name(self, url_name: str) -> Optional[PageDefinition]:
        self._ensure_bootstrap()
        key = self._by_url_name.get(url_name)
        return self._registry.get(key) if key else None

    def all_pages(self) -> List[PageDefinition]:
        self._ensure_bootstrap()
        return list(self._registry.values())

    def get_portal_pages(self, portal_type: str) -> List[PageDefinition]:
        self._ensure_bootstrap()
        return [p for p in self._registry.values() if p.portal_type == portal_type and p.is_active]

    def _ensure_bootstrap(self) -> None:
        if not self._bootstrapped:
            self._bootstrap_core_pages()
            self._bootstrapped = True

    def _bootstrap_core_pages(self) -> None:
        """
        Populate canonical core pages matching the Phase 7 inventory and navigation.
        """
        initial_pages = [
            # Reports (Phase 13D-13 ACCEPTED)
            PageDefinition("all_transactions", "reports", "All Transactions", "reports:all_transactions", PORTAL_CORE_ERP, "reports.advanced", None, "Reports", "bi-receipt", 80, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("roj_namcha", "reports", "Roj Namcha", "reports:roj_namcha", PORTAL_CORE_ERP, "reports.advanced", None, "Reports", "bi-journal-check", 85, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("bank_book", "reports", "Bank Book", "reports:bank_book", PORTAL_CORE_ERP, "reports.advanced", None, "Reports", "bi-bank", 90, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("receipt_report", "reports", "Receipt Report", "reports:receipt_report", PORTAL_CORE_ERP, "reports.advanced", None, "Reports", "bi-receipt", 95, localization_status=LOCALE_STATUS_ACCEPTED),

            # Company
            PageDefinition("company_overview", "company", "Company Overview", "company:overview", PORTAL_CORE_ERP, "settings.advanced", None, "Company", "bi-speedometer2", 10, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("company_profile", "company", "Company Profile", "company:profile", PORTAL_CORE_ERP, "settings.advanced", None, "Company", "bi-building-gear", 20, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("company_settings", "settings", "Company Settings", "core_settings:dashboard", PORTAL_CORE_ERP, "settings.advanced", None, "Company", "bi-sliders", 30, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("payment_gateways", "company", "Payment Gateways", "company:payment_gateways", PORTAL_CORE_ERP, "settings.advanced", None, "Company", "bi-credit-card-2-front", 40, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("payment_operations", "company", "Payment Operations", "company:payment_operations", PORTAL_CORE_ERP, "settings.advanced", None, "Company", "bi-activity", 50, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("company_users", "company", "Company Users", "company:users", PORTAL_CORE_ERP, "billing.users_manage", None, "Company", "bi-people", 60, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("company_backup", "company", "Backup & Restore", "core_settings:company_backup", PORTAL_CORE_ERP, "settings.advanced", None, "Company", "bi-cloud-arrow-down", 70, localization_status=LOCALE_STATUS_ACCEPTED),

            # Accounting
            PageDefinition("transactions", "accounting", "Transactions", "khataapp:transaction_list", PORTAL_CORE_ERP, "billing.invoices", None, "Accounting", "bi-arrow-left-right", 100, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("journal_vouchers", "accounting", "Journal Vouchers", "ledger:journal_voucher_list", PORTAL_CORE_ERP, "billing.invoices", None, "Accounting", "bi-journal-text", 110, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("trial_balance", "accounting", "Trial Balance", "reports:erp_trial_balance", PORTAL_CORE_ERP, "reports.advanced", None, "Accounting", "bi-bar-chart-line", 120, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("profit_loss", "accounting", "Profit & Loss", "reports:profit_loss", PORTAL_CORE_ERP, "reports.advanced", None, "Accounting", "bi-graph-up-arrow", 130, localization_status=LOCALE_STATUS_ACCEPTED),

            # Sales & Billing
            PageDefinition("invoices", "commerce", "Invoice List", "commerce:invoice_list", PORTAL_CORE_ERP, "billing.invoices", None, "Sales & Billing", "bi-receipt-cutoff", 200, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("billing_history", "billing", "Billing History", "billing:billing_history", PORTAL_CORE_ERP, "billing.invoices", None, "Sales & Billing", "bi-clock-history", 210, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("payments", "commerce", "Payments", "commerce:payment_list", PORTAL_CORE_ERP, "billing.invoices", None, "Sales & Billing", "bi-cash-coin", 220, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("sales_orders", "commerce", "Sales Orders", "commerce:sales_order_list", PORTAL_CORE_ERP, "commerce.orders", None, "Sales & Billing", "bi-bag-check", 230, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("purchase_orders", "commerce", "Purchase Orders", "commerce:purchase_order_list", PORTAL_CORE_ERP, "commerce.orders", None, "Sales & Billing", "bi-cart-check", 235, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("purchase_order_create", "commerce", "Create Purchase Order", "commerce:purchase_order_create", PORTAL_CORE_ERP, "commerce.orders", None, "Sales & Billing", "bi-plus-circle", 236, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("quotations", "commerce", "Quotations", "commerce:quotation_list", PORTAL_CORE_ERP, "commerce.orders", None, "Sales & Billing", "bi-file-earmark-text", 240, localization_status=LOCALE_STATUS_ACCEPTED),

            # Inventory
            PageDefinition("products", "inventory", "Item Master", "commerce:product_list", PORTAL_CORE_ERP, "commerce.inventory", None, "Inventory", "bi-box", 300, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("categories", "inventory", "Item Group", "commerce:add_category", PORTAL_CORE_ERP, "commerce.inventory", None, "Inventory", "bi-tags", 310, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("warehouses", "inventory", "Material Centre", "commerce:warehouse_list", PORTAL_CORE_ERP, "commerce.inventory", None, "Inventory", "bi-building", 320, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("warehouse_groups", "inventory", "Material Centre Group", "commerce:warehouse_group_list", PORTAL_CORE_ERP, "commerce.inventory", None, "Inventory", "bi-diagram-3", 330, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("units", "inventory", "Unit Master", "commerce:unit_list", PORTAL_CORE_ERP, "commerce.inventory", None, "Inventory", "bi-rulers", 340, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("unit_conversions", "inventory", "Unit Conversion", "commerce:unit_conversion_list", PORTAL_CORE_ERP, "commerce.inventory", None, "Inventory", "bi-arrow-left-right", 350, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("stock_transfers", "inventory", "Stock Transfer", "ledger:stock_transfer_list", PORTAL_CORE_ERP, "inventory.stock_transfer", None, "Inventory", "bi-arrow-repeat", 360, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("low_stock", "inventory", "Low Stock", "reports:low_stock", PORTAL_CORE_ERP, "reports.advanced", None, "Inventory", "bi-exclamation-triangle", 370, localization_status=LOCALE_STATUS_ACCEPTED),

            # POS
            PageDefinition("pos_billing", "pos", "POS Billing", "pos-ui", PORTAL_SPECIALIZED, "perm:pos.view_posterminal", None, "POS", "bi-cash-register", 400, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("self_checkout", "pos", "Self Checkout", "selfcheckout:kiosk", PORTAL_SPECIALIZED, "perm:selfcheckout.view_checkoutsession", None, "POS", "bi-upc-scan", 410, localization_status=LOCALE_STATUS_ACCEPTED),

            # Customers & Parties
            PageDefinition("parties", "parties", "Parties", "khataapp:party_list", PORTAL_CORE_ERP, "commerce.suppliers", None, "Customers & Parties", "bi-people", 500, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("supplier_advances", "suppliers", "Supplier Advances", "khataapp:supplier_advances_dashboard", PORTAL_CORE_ERP, "supplier_advances.view", None, "Suppliers & Vendors", "bi-cash-stack", 502, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("supplier_advance_create", "suppliers", "Issue Supplier Advance", "khataapp:supplier_advance_create", PORTAL_CORE_ERP, "supplier_advances.create", None, "Suppliers & Vendors", "bi-plus-circle", 503, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("crm_customers", "crm", "CRM Customers", "crm:customers_list", PORTAL_CORE_ERP, "commerce.orders", None, "Customers & Parties", "bi-people", 505, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("portal_manage_customers", "portal", "Customer Portal", "portal:manage_customers", PORTAL_CORE_ERP, "portal.customer", None, "Customers & Parties", "bi-person-workspace", 510, localization_status=LOCALE_STATUS_ACCEPTED),

            # External Customer/Supplier Portal
            PageDefinition("client_portal_home", "portal", "Client Portal Home", "portal:home", PORTAL_CUSTOMER_SUPPLIER, None, None, None, "bi-speedometer2", 600, localization_status=LOCALE_STATUS_ACCEPTED),
            PageDefinition("client_portal_invoices", "portal", "Client Invoices", "portal:invoice_list", PORTAL_CUSTOMER_SUPPLIER, None, None, None, "bi-receipt", 610, localization_status=LOCALE_STATUS_ACCEPTED),

            # Enterprise Control Center (ECC)
            PageDefinition("ecc_dashboard", "ecc", "Enterprise Dashboard Hub", "enterprise_control_center:dashboard_hub", PORTAL_ECC, None, None, "Admin & Management", "bi-speedometer2", 700, staff_only=True, localization_status=LOCALE_STATUS_ACCEPTED),

            # Vendor Storefront
            PageDefinition("vendor_dashboard", "storefront", "Vendor Dashboard", "/store/demo/vendor/", PORTAL_VENDOR_STOREFRONT, "commerce.orders", None, "E-commerce", "bi-shop-window", 800, localization_status=LOCALE_STATUS_ACCEPTED),

            # Content Studio
            PageDefinition("content_studio_dashboard", "content_studio", "Content Studio", "content_studio:dashboard", PORTAL_CONTENT_STUDIO, "settings.advanced", None, "Workspace", "bi-palette", 900, localization_status=LOCALE_STATUS_ACCEPTED),
        ]

        for p in initial_pages:
            self.register(p)


# Global singleton page registry
page_registry = UniversalPageRegistry()


# ---------------------------------------------------------------------------
# Portal Shell Resolver
# ---------------------------------------------------------------------------
def resolve_page_shell(request: Any, page_or_key: PageDefinition | str) -> str:
    """
    Centralized, validated portal shell resolver.
    Returns the exact approved base template for the page's assigned portal.
    Guarantees no arbitrary template path execution.
    """
    if isinstance(page_or_key, str):
        page = page_registry.get(page_or_key) or page_registry.get_by_url_name(page_or_key)
    else:
        page = page_or_key

    if not page:
        logger.warning("Unregistered page '%s' requested shell resolution. Defaulting safely to Core ERP shell.", page_or_key)
        return APPROVED_PORTAL_SHELLS[PORTAL_CORE_ERP]

    portal = page.portal_type
    shell = APPROVED_PORTAL_SHELLS.get(portal)
    if not shell:
        logger.error("Unknown portal_type '%s' for page '%s'. Safe fallback to Core ERP shell.", portal, page.page_key)
        return APPROVED_PORTAL_SHELLS[PORTAL_CORE_ERP]

    return shell
