import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from django.core.management import call_command

print("Running makemigrations khataapp...")
call_command("makemigrations", "khataapp", interactive=False)

print("Running migrate khataapp...")
call_command("migrate", "khataapp", interactive=False)
print("Migration completed successfully!")
