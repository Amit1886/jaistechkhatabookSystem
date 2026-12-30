with open('locale/hi/LC_MESSAGES/django.po', 'r', encoding='utf-8') as f:
    hi_po = f.read()

checks = [
    'All Transactions', 'Total Entries', 'Total Credit (In)', 'Total Debit (Out)',
    'Actions', 'Apply', 'Reset', 'Print', 'Excel', 'PDF', 'Date', 'Amount',
    'Search', 'Category', 'SKU', 'Status', 'Product', 'Stock', 'Price',
    'Warehouse', 'Location', 'Capacity', 'Payment', 'Invoice', 'Order', 'Party',
    'Method', 'Reference', 'Quotations', 'Quotation List', 'Valid Till', 'Total',
    'Customers', 'Deals', 'Parties', 'Billing History', 'Company Overview'
]

for c in checks:
    target = f'msgid "{c}"'
    found = target in hi_po
    print(f"{c:25}: {'FOUND' if found else 'MISSING'}")

