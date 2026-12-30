import os, sys, django
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
django.setup()
from django.contrib.auth import get_user_model
from bank_import.models import BankAccount
from bank_import.brs_service import compute_comprehensive_brs

User = get_user_model()
user = User.objects.filter(is_superuser=True).first() or User.objects.first()

for ba in BankAccount.objects.filter(connection__owner=user):
    brs = compute_comprehensive_brs(user, ba.id)
    print(f"Account #{ba.id} ({ba.account_holder_name} - {ba.account_number_masked}):")
    print(f"  Bank Statement Balance: ₹{brs['bank_statement_balance']:,.2f}")
    print(f"  Cash Book Balance:      ₹{brs['cash_book_balance']:,.2f}")
    print(f"  Direct Credits:         ₹{brs['direct_credits']:,.2f}")
    print(f"  Direct Debits:          ₹{brs['direct_debits']:,.2f}")
    print(f"  Adjusted Cash Book:     ₹{brs['adjusted_cash_book']:,.2f}")
    print(f"  Unexplained Difference: ₹{brs['unexplained_difference']:,.2f}")
    print(f"  Verdict:                {brs['status_verdict']}")
    print(f"  Note:                   {brs['explanation_note']}\n")
