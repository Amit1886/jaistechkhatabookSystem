import re, glob, os

files = [
    'templates/reports/all_transactions.html',
    'templates/reports/roj_namcha.html',
    'templates/reports/bank_book.html',
    'templates/reports/receipt_report.html',
    'commerce/templates/commerce/product_list.html',
    'commerce/templates/commerce/partials/product_list_rows.html',
    'commerce/templates/commerce/warehouse_list.html',
    'commerce/templates/commerce/partials/warehouse_list_rows.html',
    'commerce/templates/commerce/payment_list.html',
    'commerce/templates/commerce/partials/payment_list_rows.html',
    'commerce/templates/commerce/partials/quotation_list_page.html',
    'commerce/templates/commerce/partials/quotation_list_rows.html',
    'crm/templates/crm/customers_list.html',
    'khataapp/templates/khataapp/party_list.html',
    'khataapp/templates/khataapp/partials/party_list_rows.html',
    'billing/templates/billing/history.html',
    'templates/company/overview.html',
    'templates/core/includes/document_action_bar.html',
    'templates/core/includes/messages.html'
]

extracted_strings = set()
for p in files:
    with open(p, 'r', encoding='utf-8') as f:
        c = f.read()
    matches = re.findall(r'{%\s*trans\s+[\'"](.*?)[\'"]\s*%}', c)
    print(f"{p:55} trans_tags={len(matches)}")
    for m in matches:
        extracted_strings.add(m)

print(f"\nTotal unique translatable strings in remediated templates: {len(extracted_strings)}")

