import os, django
os.environ['DJANGO_SETTINGS_MODULE'] = 'khatapro.settings'
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
django.setup()
from django.template.loader import render_to_string
from khataapp.models import Party
from commerce.models import Quotation
from django.contrib.auth import get_user_model
from types import SimpleNamespace

p = Party.objects.first()
q = Quotation.objects.first()

templates_to_test = [
    ('reports/day_book.html', {
        'date': '2026-11-07',
        'transactions': [SimpleNamespace(id=1, party=p, voucher_type='RECEIPT', amount=100.0, payment_mode='CASH', notes='Test entry')]
    }),
    ('reports/quotation_report.html', {
        'quotations': [q] if q else [SimpleNamespace(id=1, quotation_number='QT-001', party=p, status='APPROVED', total_amount=500.0, created_at=None)]
    }),
    ('reports/party_ledger.html', {
        'selected_party_obj': p,
        'ledger_items': [SimpleNamespace(date='2026-11-07', voucher_type='PAYMENT', voucher_no='V-01', debit=100, credit=0, balance=100, narration='Test', action_url='/app/transactions/1/')]
    }),
    ('reports/checklist_list.html', {
        'checklists': [SimpleNamespace(id=1, title='Daily Audit', notes='Test notes', frequency='DAILY', is_active=True, completed_items=1, total_items=2, progress_percent=50, created_at=None)]
    }),
    ('reports/query_list.html', {
        'queries': [SimpleNamespace(id=1, subject='Clarification', priority='MEDIUM', status='OPEN', category='TAX', assigned_to=None, created_by=None, created_at=None)]
    }),
]

for t_name, ctx in templates_to_test:
    rendered = render_to_string(t_name, ctx)
    has_group = 'action-icon-group' in rendered
    has_btn = 'action-icon-btn' in rendered
    print(f"{t_name}: action-icon-group={has_group}, action-icon-btn={has_btn}")

