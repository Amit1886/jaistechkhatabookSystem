from __future__ import annotations

ERP_DEPARTMENTS = [
    {"key": "sales", "label": "Sales & Billing"},
    {"key": "purchase", "label": "Purchase & Supplier"},
    {"key": "payments", "label": "Payment & Receipts"},
    {"key": "accounting", "label": "Accounting"},
    {"key": "inventory", "label": "Inventory"},
    {"key": "gst_reports", "label": "GST & Business Reports"},
]

ERP_VARIANTS = [
    {"key": "classic", "label": "Classic"},
    {"key": "modern", "label": "Modern"},
    {"key": "compact", "label": "Compact"},
    {"key": "detailed", "label": "Detailed"},
    {"key": "summary", "label": "Summary"},
]

ERP_CATEGORIES = [
    # 1. Sales & Billing (9)
    {"key": "erp-invoice", "label": "Invoice", "department": "sales"},
    {"key": "erp-tax-invoice", "label": "Tax Invoice", "department": "sales"},
    {"key": "erp-quotation", "label": "Quotation", "department": "sales"},
    {"key": "erp-estimate", "label": "Estimate", "department": "sales"},
    {"key": "erp-sales-order", "label": "Sales Order", "department": "sales"},
    {"key": "erp-sales-voucher", "label": "Sales Voucher", "department": "sales"},
    {"key": "erp-delivery-challan", "label": "Delivery Challan", "department": "sales"},
    {"key": "erp-credit-note", "label": "Credit Note", "department": "sales"},
    {"key": "erp-debit-note", "label": "Debit Note", "department": "sales"},
    # 2. Purchase & Supplier (6)
    {"key": "erp-purchase-order", "label": "Purchase Order", "department": "purchase"},
    {"key": "erp-purchase-bill", "label": "Purchase Bill", "department": "purchase"},
    {"key": "erp-purchase-voucher", "label": "Purchase Voucher", "department": "purchase"},
    {"key": "erp-purchase-return", "label": "Purchase Return", "department": "purchase"},
    {"key": "erp-supplier-receipt", "label": "Supplier Receipt", "department": "purchase"},
    {"key": "erp-supplier-statement", "label": "Supplier Statement", "department": "purchase"},
    # 3. Payment & Receipts (6)
    {"key": "erp-customer-receipt", "label": "Customer Receipt", "department": "payments"},
    {"key": "erp-payment-receipt", "label": "Payment Receipt", "department": "payments"},
    {"key": "erp-receipt-voucher", "label": "Receipt Voucher", "department": "payments"},
    {"key": "erp-payment-voucher", "label": "Payment Voucher", "department": "payments"},
    {"key": "erp-cash-voucher", "label": "Cash Voucher", "department": "payments"},
    {"key": "erp-bank-voucher", "label": "Bank Voucher", "department": "payments"},
    # 4. Accounting (11)
    {"key": "erp-party-ledger", "label": "Party Ledger", "department": "accounting"},
    {"key": "erp-customer-ledger", "label": "Customer Ledger", "department": "accounting"},
    {"key": "erp-supplier-ledger", "label": "Supplier Ledger", "department": "accounting"},
    {"key": "erp-general-ledger", "label": "General Ledger", "department": "accounting"},
    {"key": "erp-cash-book", "label": "Cash Book", "department": "accounting"},
    {"key": "erp-bank-book", "label": "Bank Book", "department": "accounting"},
    {"key": "erp-day-book", "label": "Day Book", "department": "accounting"},
    {"key": "erp-journal-register", "label": "Journal Register", "department": "accounting"},
    {"key": "erp-trial-balance", "label": "Trial Balance", "department": "accounting"},
    {"key": "erp-profit-loss", "label": "Profit & Loss", "department": "accounting"},
    {"key": "erp-balance-sheet", "label": "Balance Sheet", "department": "accounting"},
    # 5. Inventory (6)
    {"key": "erp-stock-register", "label": "Stock Register", "department": "inventory"},
    {"key": "erp-stock-ledger", "label": "Stock Ledger", "department": "inventory"},
    {"key": "erp-stock-movement", "label": "Stock Movement", "department": "inventory"},
    {"key": "erp-stock-valuation", "label": "Stock Valuation", "department": "inventory"},
    {"key": "erp-low-stock-report", "label": "Low Stock Report", "department": "inventory"},
    {"key": "erp-product-sales-report", "label": "Product-wise Sales Report", "department": "inventory"},
    # 6. GST & Business Reports (5)
    {"key": "erp-gst-summary", "label": "GST Summary", "department": "gst_reports"},
    {"key": "erp-gstr1-working", "label": "GSTR-1 Working", "department": "gst_reports"},
    {"key": "erp-gstr3b-working", "label": "GSTR-3B Working", "department": "gst_reports"},
    {"key": "erp-tax-register", "label": "Tax Register", "department": "gst_reports"},
    {"key": "erp-sales-register", "label": "Sales Register", "department": "gst_reports"},
]
