import os
import sys

# Ensure project root is in sys.path
sys.path.insert(0, r'C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')

import django
django.setup()

from khataapp.models import SupplierPayment, Party
from commerce.models import Order

print("=== SupplierPayment Fields ===")
for f in SupplierPayment._meta.get_fields():
    print(f.name, type(f).__name__)

print("\n=== Order Fields (sample) ===")
for f in Order._meta.get_fields():
    if any(k in f.name for k in ['due', 'party', 'supplier', 'total', 'status', 'type', 'order']):
        print(f.name, type(f).__name__)
