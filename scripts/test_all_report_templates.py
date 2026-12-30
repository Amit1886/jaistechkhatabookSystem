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
    ('reports/all_transactions.html', {'transactions': [SimpleNamespace(id=1, amount=100, party=p, payment_mode='CASH', notes='n')]}),
    ('reports/cash_book.html', {'transactions': [SimpleNamespace(id=1, amount=100, party=p, payment_mode='CASH', notes='n')]}),
    ('reports/day_book.html', {'transactions': [SimpleNamespace(id=1, party=p, voucher_type='RECEIPT', amount=100.0, payment_mode='CASH', notes='n')]}),
    ('reports/purchase_report.html', {'purchases': [SimpleNamespace(id=1, amount=100, party=p, payment_mode='CASH', notes='n')]}),
    ('reports/sales_report.html', {'sales': [SimpleNamespace(id=1, amount=100, party=p, payment_mode='CASH', notes='n')]}),
    ('reports/stock_summary.html', {'products': [SimpleNamespace(id=1, name='Item 1', sku='SKU-01', stock=10, min_stock=2)]}),
    ('reports/voucher_report.html', {'vouchers': [SimpleNamespace(id=1, party=p, amount=100, voucher_type='SALES')]}),
    ('reports/outstanding.html', {'parties': [p] if p else []}),
    ('reports/party_ledger.html', {'selected_party_obj': p, 'itemized_entries': [SimpleNamespace(id=1, date='2026-11-07', voucher_type='PAYMENT', voucher_no='V-01', debit=100, credit=0, balance=100, narration='Test', action_url='/app/transactions/1/')]}),
    ('reports/quotation_report.html', {'quotations': [q] if q else [SimpleNamespace(id=1, quotation_number='QT-001', party=p, status='APPROVED', total_amount=500.0, created_at=None)]}),
    ('reports/checklist_list.html', {'checklists': [SimpleNamespace(id=1, title='Daily Audit', notes='Test notes', frequency='DAILY', is_active=True, completed_items=1, total_items=2, progress_percent=50, created_at=None)]}),
    ('reports/query_list.html', {'tickets': [SimpleNamespace(id=1, subject='Clarification', priority='MEDIUM', status='OPEN', category='TAX', assigned_to=None, created_by=None, created_at=None)]}),
]

all_pass = True
for t_name, ctx in templates_to_test:
    rendered = render_to_string(t_name, ctx)
    has_group = 'action-icon-group' in rendered
    has_btn = 'action-icon-btn' in rendered
    passed = has_group and has_btn
    if not passed:
        all_pass = False
    print(f"[{'PASS' if passed else 'FAIL'}] {t_name}: action-icon-group={has_group}, action-icon-btn={has_btn}")

print(f"\nAll report templates verification result: {'100% PASSED' if all_pass else 'SOME FAILED'}")
