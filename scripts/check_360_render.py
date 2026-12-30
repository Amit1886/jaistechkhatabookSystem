import os, sys, django
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
django.setup()

from django.template.loader import render_to_string
from core.services.transaction_360 import resolve_transaction_360

res = resolve_transaction_360(ref_type='payment', ref_id=3)
html = render_to_string('bank_import/transaction_360.html', res)
print('Chain rendered:', 'Interactive Sequential Transaction Chain' in html)
print('Payment source rendered:', 'Payment Source & Liquidity Traceability' in html)
print('HTML length:', len(html))
