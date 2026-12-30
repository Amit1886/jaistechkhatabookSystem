import os, sys

sys.path.insert(0, os.getcwd())
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = '1'

import django
django.setup()

from django.test import RequestFactory
from django.contrib.auth import get_user_model
from django.contrib.messages.storage.fallback import FallbackStorage
from django.db import transaction
from bank_import.models import BankTransaction
from bank_import.views import bank_transaction_gl_correction_preview_view

User = get_user_model()
u1 = User.objects.get(id=1) # Shadab (maker)
u2 = User.objects.get(id=2) # admin (checker/superuser)

print("User 1:", u1.username, "User 2:", u2.username)

with transaction.atomic():
    sid = transaction.savepoint()
    try:
        rf = RequestFactory()
        
        # Test 1: User 1 (Maker) tries to approve own request
        req1 = rf.post('/banking/transaction/24/gl-correction/', {'action': 'approve_correction', 'approval_notes': 'Test self approve'})
        req1.user = u1
        setattr(req1, 'session', {})
        setattr(req1, '_messages', FallbackStorage(req1))
        
        resp1 = bank_transaction_gl_correction_preview_view(req1, 24)
        messages1 = [m.message for m in req1._messages]
        print("Test 1 (Maker self-approval): Messages:", messages1)
        
        # Test 2: Ordinary user attempts approval
        u_ordinary = User(username='test_accountant_user', email='test_accountant_user@example.com', is_staff=False, is_superuser=False)
        u_ordinary.save()
        req2 = rf.post('/banking/transaction/24/gl-correction/', {'action': 'approve_correction', 'approval_notes': 'Test accountant approve'})
        req2.user = u_ordinary
        setattr(req2, 'session', {})
        setattr(req2, '_messages', FallbackStorage(req2))
        
        resp2 = bank_transaction_gl_correction_preview_view(req2, 24)
        messages2 = [m.message for m in req2._messages]
        print("Test 2 (Ordinary accountant approval): Messages:", messages2)
        
    finally:
        transaction.savepoint_rollback(sid)
        print("Rollback executed cleanly. Zero database mutations.")
