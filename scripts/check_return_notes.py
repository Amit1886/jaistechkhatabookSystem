import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from ledger.models import ReturnNote
print("ReturnNotes count:", ReturnNote.objects.count())
for rn in ReturnNote.objects.all():
    print(f"ID={rn.id}, type={rn.note_type}, status={rn.status}, total={rn.total_amount}, owner={rn.owner}")
