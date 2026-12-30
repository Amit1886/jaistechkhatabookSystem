from __future__ import annotations

from typing import Any

from content_studio.models import DesignProject
from printer_config.canvas_adapter import CanvasToPrintAdapter
from printer_config.models import PrintDocumentType, PrintPaperSize, PrintTemplate


class ReportContextAdapter:
    """
    Maps existing computed Accounting, Inventory, and GST report contexts
    to CanvasToPrintAdapter placeholders without recalculating any financial,
    ledger, stock, or tax values.
    """

    SUPPORTED_REPORT_CATEGORIES = {
        "erp-party-ledger",
        "erp-customer-ledger",
        "erp-supplier-ledger",
        "erp-general-ledger",
        "erp-cash-book",
        "erp-bank-book",
        "erp-day-book",
        "erp-journal-register",
        "erp-trial-balance",
        "erp-profit-loss",
        "erp-balance-sheet",
        "erp-stock-register",
        "erp-stock-ledger",
        "erp-stock-movement",
        "erp-stock-valuation",
        "erp-low-stock-report",
        "erp-product-sales-report",
        "erp-gst-summary",
        "erp-sales-register",
    }

    BACKEND_PENDING_CATEGORIES = {
        "erp-gstr1-working",
        "erp-gstr3b-working",
        "erp-tax-register",
    }

    def __init__(
        self,
        *,
        report_category: str,
        design_project: DesignProject,
        owner,
        paper_size: str = PrintPaperSize.A4,
    ):
        if design_project.owner_id != owner.id and not getattr(owner, "is_superuser", False):
            raise PermissionError("You do not have permission to use another tenant's DesignProject.")
        self.report_category = report_category
        self.design_project = design_project
        self.owner = owner
        self.paper_size = paper_size

    def build_mapped_context(self, report_context: dict[str, Any]) -> dict[str, Any]:
        raw_rows = (
            report_context.get("rows")
            or report_context.get("entries")
            or report_context.get("items")
            or report_context.get("accounts")
            or report_context.get("products")
            or []
        )
        mapped_items = []
        for row in raw_rows:
            if isinstance(row, dict):
                mapped_items.append(
                    {
                        "name": row.get("name") or row.get("account") or row.get("particulars") or row.get("product") or "",
                        "qty": row.get("qty") or row.get("debit") or row.get("in_qty") or "",
                        "rate": row.get("rate") or row.get("credit") or row.get("out_qty") or "",
                        "amount": row.get("amount") or row.get("balance") or row.get("total") or "",
                    }
                )

        totals = report_context.get("totals") or {}
        return {
            "company": report_context.get("company") or {"name": ""},
            "document": {
                "number": report_context.get("report_title") or self.report_category,
                "date": report_context.get("date_range") or report_context.get("as_of") or "",
            },
            "party": report_context.get("party") or {"name": "", "address": ""},
            "items": mapped_items,
            "totals": {
                "subtotal": totals.get("subtotal", report_context.get("total_debit", "")),
                "tax": totals.get("tax", report_context.get("total_tax", "")),
                "grand_total": totals.get("grand_total", report_context.get("closing_balance", "")),
            },
        }

    def render_html(self, report_context: dict[str, Any]) -> tuple[str, str]:
        if self.report_category in self.BACKEND_PENDING_CATEGORIES:
            raise ValueError(f"Report category '{self.report_category}' requires dedicated backend implementation.")
        mapped = self.build_mapped_context(report_context)
        virtual_tpl = PrintTemplate(
            name=f"Report {self.report_category}",
            slug=f"virtual-{self.report_category}",
            document_type=PrintDocumentType.INVOICE,
            html_template="",
            design_project=self.design_project,
            paper_size=self.paper_size,
            placeholder_whitelist=[
                "company.name",
                "document.number",
                "document.date",
                "party.name",
                "party.address",
                "totals.subtotal",
                "totals.tax",
                "totals.grand_total",
            ],
        )
        return CanvasToPrintAdapter(virtual_tpl).render_html(mapped, paper_size=self.paper_size)
