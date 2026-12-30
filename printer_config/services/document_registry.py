"""
Central Document Registry & Future Service Auto-Integration Contract.
Any new ERP module registers a DocumentProviderContract here to automatically
expose its document category, supported formats, and permissions to the platform.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


@dataclass(frozen=True)
class DocumentProviderContract:
    provider_id: str
    document_category: str
    display_name: str
    supported_formats: Tuple[str, ...] = ("html", "print", "pdf")
    supports_custom_fields: bool = True
    supports_share: bool = False
    permission_required: str = "login_required"
    integrated_with_resolver: bool = False
    notes: str = ""


class DocumentRegistry:
    _providers: Dict[str, DocumentProviderContract] = {}

    @classmethod
    def register(cls, contract: DocumentProviderContract) -> None:
        cls._providers[contract.provider_id] = contract

    @classmethod
    def get(cls, provider_id: str) -> Optional[DocumentProviderContract]:
        return cls._providers.get(provider_id)

    @classmethod
    def all_providers(cls) -> List[DocumentProviderContract]:
        return list(cls._providers.values())

    @classmethod
    def by_category(cls, category: str) -> List[DocumentProviderContract]:
        return [p for p in cls._providers.values() if p.document_category == category]


# Built-in ERP document provider registrations
DocumentRegistry.register(
    DocumentProviderContract(
        provider_id="commerce.invoice_print",
        document_category="invoice",
        display_name="Sales / GST Invoice",
        supported_formats=("html", "print", "pdf"),
        supports_share=True,
        integrated_with_resolver=True,
    )
)
DocumentRegistry.register(
    DocumentProviderContract(
        provider_id="commerce.sales_voucher_print",
        document_category="sales_voucher",
        display_name="Sales Voucher",
        supported_formats=("html", "print", "pdf"),
        integrated_with_resolver=True,
    )
)
DocumentRegistry.register(
    DocumentProviderContract(
        provider_id="commerce.order_pdf",
        document_category="order",
        display_name="Sales Order",
        supported_formats=("pdf",),
        integrated_with_resolver=True,
    )
)
DocumentRegistry.register(
    DocumentProviderContract(
        provider_id="ledger.universal_receipt",
        document_category="receipt",
        display_name="Universal Receipt",
        supported_formats=("html", "print", "pdf"),
        integrated_with_resolver=True,
    )
)
DocumentRegistry.register(
    DocumentProviderContract(
        provider_id="accounts.party_ledger_pdf",
        document_category="report",
        display_name="Party Ledger",
        supported_formats=("html", "print", "pdf"),
        integrated_with_resolver=True,
    )
)
DocumentRegistry.register(
    DocumentProviderContract(
        provider_id="pos.thermal_receipt",
        document_category="pos_receipt",
        display_name="POS Thermal Receipt",
        supported_formats=("html", "print", "thermal"),
        integrated_with_resolver=True,
    )
)
DocumentRegistry.register(
    DocumentProviderContract(
        provider_id="selfcheckout.order_receipt",
        document_category="receipt",
        display_name="Self-Checkout Receipt",
        supported_formats=("html", "print", "pdf"),
        integrated_with_resolver=True,
    )
)
DocumentRegistry.register(
    DocumentProviderContract(
        provider_id="storefront.ecommerce_invoice",
        document_category="invoice",
        display_name="E-Commerce Invoice",
        supported_formats=("html", "pdf"),
        integrated_with_resolver=True,
        notes="Shared with commerce.invoice_print",
    )
)
DocumentRegistry.register(
    DocumentProviderContract(
        provider_id="vendors.purchase_order",
        document_category="purchase_order",
        display_name="Vendor Purchase Order / Statement",
        supported_formats=("html", "print", "pdf"),
        integrated_with_resolver=True,
    )
)
