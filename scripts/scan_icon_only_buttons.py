import re, os

files_to_check = [
    'khataapp/templates/khataapp/transaction_list.html',
    'commerce/templates/commerce/invoice_list.html',
    'commerce/templates/commerce/payment_list.html',
    'khataapp/templates/khataapp/party_list.html',
    'templates/company/communication_hub.html',
    'portal/templates/portal/customer_dashboard.html',
    'portal/templates/portal/customer_chat.html',
]

for fp in files_to_check:
    print('Checking:', fp)
    with open(fp, 'r', encoding='utf-8') as f:
        html = f.read()
    
    btns = re.findall(r'<a\s+[^>]*class=["\'][^"\']*btn[^"\']*["\'][^>]*>.*?</a>|<button\s+[^>]*>.*?</button>', html, re.DOTALL | re.IGNORECASE)
    print(f'  Found {len(btns)} buttons/links')
    
    icon_only = []
    for b in btns:
        text = re.sub(r'<[^>]+>', '', b).strip()
        has_icon = 'bi-' in b or '<svg' in b or '<i' in b
        # Ignore close buttons in alerts/modals like btn-close or aria-label="Close"
        if 'btn-close' in b or 'aria-label="Close"' in b or 'modal' in b and not text:
            continue
        if has_icon and (not text or len(text) <= 1):
            clean_b = re.sub(r'\s+', ' ', b)[:120]
            icon_only.append(clean_b)
            
    print(f'  Icon-only action buttons: {len(icon_only)}')
    for io in icon_only[:8]:
        print('    -', io)

