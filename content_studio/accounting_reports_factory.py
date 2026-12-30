"""Factory for the 22 Accounting master DesignTemplate configurations (IDs 55-76)."""

ACCOUNTING_REPORT_CATEGORIES = {
    "erp-party-ledger": {
        "title": "PARTY LEDGER",
        "columns_compact": "Date | Particulars | Debit | Credit | Balance",
        "columns_detailed": "Date | Voucher | Particulars | Opening | Debit | Credit | Closing",
    },
    "erp-customer-ledger": {
        "title": "CUSTOMER LEDGER",
        "columns_compact": "Date | Invoice/Ref | Debit | Credit | Due",
        "columns_detailed": "Date | Ref | Narration | Opening | Debit | Credit | Outstanding",
    },
    "erp-supplier-ledger": {
        "title": "SUPPLIER LEDGER",
        "columns_compact": "Date | Bill/Ref | Debit | Credit | Payable",
        "columns_detailed": "Date | Ref | Narration | Opening | Debit | Credit | Payable",
    },
    "erp-general-ledger": {
        "title": "GENERAL LEDGER",
        "columns_compact": "Date | Account | Debit | Credit | Balance",
        "columns_detailed": "Date | Account | Voucher | Narration | Debit | Credit | Balance",
    },
    "erp-cash-book": {
        "title": "CASH BOOK",
        "columns_compact": "Date | Particulars | Receipt | Payment | Cash Balance",
        "columns_detailed": "Date | Voucher | Particulars | Narration | Receipt | Payment | Cash Balance",
    },
    "erp-bank-book": {
        "title": "BANK BOOK",
        "columns_compact": "Date | Particulars | Deposit | Withdrawal | Bank Balance",
        "columns_detailed": "Date | Bank/Ref | Particulars | Cheque/UTR | Deposit | Withdrawal | Balance",
    },
    "erp-day-book": {
        "title": "DAY BOOK",
        "columns_compact": "Date | Voucher | Account | Debit | Credit",
        "columns_detailed": "Date | Voucher | Account | Narration | Debit | Credit",
    },
    "erp-journal-register": {
        "title": "JOURNAL REGISTER",
        "columns_compact": "Date | Journal No | Debit Account | Credit Account | Amount",
        "columns_detailed": "Date | Journal No | Debit Account | Credit Account | Narration | Amount",
    },
    "erp-trial-balance": {
        "title": "TRIAL BALANCE",
        "columns_compact": "Account | Debit | Credit",
        "columns_detailed": "Account Code | Account Name | Group | Debit | Credit",
    },
    "erp-profit-loss": {
        "title": "PROFIT & LOSS",
        "columns_compact": "Particulars | Amount",
        "columns_detailed": "Group | Account | Prior Period | Current Period",
    },
    "erp-balance-sheet": {
        "title": "BALANCE SHEET",
        "columns_compact": "Liabilities / Assets | Amount",
        "columns_detailed": "Classification | Account | Schedule | Amount",
    },
}


def build_accounting_reports_config(category: str, variant: str) -> dict:
    """Return a complete, visually distinct A4 scene config for Compact or Detailed."""
    spec = ACCOUNTING_REPORT_CATEGORIES[category]
    is_detailed = variant.lower() == "detailed"
    accent = "#1d4ed8" if is_detailed else "#1e293b"
    header_bg = "#eff6ff" if is_detailed else "#f8fafc"
    cols = spec["columns_detailed"] if is_detailed else spec["columns_compact"]
    elements = [
        {"element_type": "shape", "x": 0, "y": 0, "width": 794, "height": 110, "z_index": 1, "content": "", "style": {"background_color": header_bg, "border_radius": 0}},
        {"element_type": "image", "x": 36, "y": 20, "width": 64, "height": 64, "z_index": 2, "content": "{{company.logo_url}}", "style": {"fit": "contain"}},
        {"element_type": "text", "x": 116, "y": 22, "width": 340, "height": 28, "z_index": 3, "content": "{{company.name}}", "style": {"font_size": 19, "font_weight": "700", "color": accent}},
        {"element_type": "text", "x": 116, "y": 52, "width": 340, "height": 36, "z_index": 3, "content": "{{company.address}} | GSTIN: {{company.gstin}}", "style": {"font_size": 11, "color": "#475569"}},
        {"element_type": "text", "x": 460, "y": 22, "width": 298, "height": 30, "z_index": 3, "content": spec["title"], "style": {"font_size": 21, "font_weight": "700", "color": accent, "text_align": "right"}},
        {"element_type": "text", "x": 460, "y": 56, "width": 298, "height": 36, "z_index": 3, "content": "Period: {{report.period}} | Generated: {{report.generated_at}}", "style": {"font_size": 11, "color": "#334155", "text_align": "right"}},
        {"element_type": "text", "x": 36, "y": 126, "width": 400, "height": 36, "z_index": 4, "content": "Scope / Filter: {{report.scope}}", "style": {"font_size": 12, "color": "#0f172a"}},
        {"element_type": "text", "x": 450, "y": 126, "width": 308, "height": 36, "z_index": 4, "content": "Opening Balance: {{totals.opening_balance}}", "style": {"font_size": 12, "font_weight": "700", "color": "#334155", "text_align": "right"}},
        {"element_type": "shape", "x": 36, "y": 176, "width": 722, "height": 32, "z_index": 5, "content": "", "style": {"background_color": accent, "border_radius": 4 if is_detailed else 0}},
        {"element_type": "text", "x": 46, "y": 183, "width": 702, "height": 20, "z_index": 6, "content": cols, "style": {"font_size": 11 if is_detailed else 12, "font_weight": "700", "color": "#ffffff"}},
        {"element_type": "text", "x": 36, "y": 216, "width": 722, "height": 540, "z_index": 6, "content": "{{items_table}}", "style": {"font_size": 11 if is_detailed else 12, "color": "#0f172a"}},
        {"element_type": "text", "x": 36, "y": 780, "width": 350, "height": 50, "z_index": 7, "content": "Total Debit: {{totals.total_debit}} | Total Credit: {{totals.total_credit}}", "style": {"font_size": 12, "font_weight": "700", "color": "#0f172a"}},
        {"element_type": "text", "x": 450, "y": 780, "width": 308, "height": 50, "z_index": 7, "content": "Closing / Net: {{totals.closing_balance}}", "style": {"font_size": 13, "font_weight": "700", "color": accent, "text_align": "right"}},
        {"element_type": "text", "x": 36, "y": 860, "width": 440, "height": 50, "z_index": 8, "content": "Notes: {{report.notes}}", "style": {"font_size": 10, "color": "#475569"}},
        {"element_type": "text", "x": 520, "y": 860, "width": 238, "height": 50, "z_index": 8, "content": "Authorized Signatory | Page {{page.number}}", "style": {"font_size": 10, "font_weight": "700", "color": "#0f172a", "text_align": "right"}},
    ]
    return {
        "schema": "jaistech.studio.scene.v1",
        "project": {"width": 794, "height": 1123, "background_color": "#FFFFFF", "metadata": {"paper_size": "A4", "variant": variant}},
        "pages": [],
        "elements": elements,
    }
