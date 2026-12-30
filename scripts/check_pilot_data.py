import sys
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'

import django
django.setup()

from reports.models import ScheduledReportDelivery, ScheduledDeliveryLog

print("Total ScheduledReportDelivery:", ScheduledReportDelivery.objects.count())
for s in ScheduledReportDelivery.objects.all():
    print(f"ID={s.id}, Name={s.name}, Active={s.is_active}, Freq={s.frequency}, Chan={s.channel}, Owner={s.owner.username}, Locked={s.is_locked}, Idemp={s.last_idempotency_key}")

print("Total ScheduledDeliveryLog:", ScheduledDeliveryLog.objects.count())
for l in ScheduledDeliveryLog.objects.order_by("-id")[:5]:
    print(f"Log ID={l.id}, SchedID={l.schedule_id}, Status={l.status}, Reconciled={l.is_reconciled}, ExecutedAt={l.executed_at}")
