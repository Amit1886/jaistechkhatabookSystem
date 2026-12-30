"""Create the e2e owner + member inside the throwaway copy of the live DB."""
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ["SQLITE_PATH"] = sys.argv[1]
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")

import django  # noqa: E402

django.setup()

from django.contrib.auth import get_user_model  # noqa: E402

User = get_user_model()
owner, _ = User.objects.get_or_create(
    email="e2e_owner@example.com",
    defaults={"username": "e2e_owner", "mobile": "9950001111", "is_staff": True},
)
owner.is_staff = True
owner.is_superuser = False
owner.set_password("pass12345")
owner.save()

member, _ = User.objects.get_or_create(
    email="e2e_member@example.com",
    defaults={"username": "e2e_member", "mobile": "9950002222"},
)
member.parent = owner
member.set_password("pass12345")
member.save()

print(f"OWNER_ID={owner.id}")
print(f"MEMBER_ID={member.id}")
