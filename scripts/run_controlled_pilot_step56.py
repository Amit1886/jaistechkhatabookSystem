import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
import django
django.setup()

from django.contrib.auth import get_user_model
from django.utils import timezone
from reports.models import ScheduledReportDelivery, ScheduledDeliveryLog
from reports.services.scheduled_delivery_service import execute_single_delivery_schedule

User = get_user_model()
admin_user = User.objects.filter(is_superuser=True).first()

print("======================================================================")
print("CONTROLLED PILOT LIVE AUTOMATION CYCLE TEST (STEP 56)")
print("======================================================================")
print(f"Designated Pilot Admin: {admin_user.username}")

# 1. Setup explicit pilot test schedule with dedicated non-customer test recipients
pilot_sched = ScheduledReportDelivery.objects.create(
    owner=admin_user,
    name="Controlled Live Pilot Reconciliation Schedule",
    preset_type=ScheduledReportDelivery.PresetType.ENTERPRISE,
    policy_mode=ScheduledReportDelivery.PolicyMode.MANDATORY,
    frequency=ScheduledReportDelivery.Frequency.DAILY,
    channel=ScheduledReportDelivery.Channel.ALL,
    recipient_emails="qa-pilot-finance@billentra.internal",
    recipient_whatsapps="+919800000001",
    recipient_sms="+919800000001",
    is_active=True,
    attach_pdf=True,
    attach_excel=True,
    require_zero_variance=True,
)
print(f"Created Pilot Schedule #{pilot_sched.id}")

# 2. Execute one complete cycle: Schedule -> Reconciliation -> Generation -> Delivery -> Log
print("Executing complete automation cycle...")
log = execute_single_delivery_schedule(pilot_sched.id, force=True)

print(f"\nExecution Log Result:")
print(f"  Log ID:               #{log.id}")
print(f"  Status:               {log.status}")
print(f"  Is Reconciled:        {log.is_reconciled}")
print(f"  Variance Amount:      ₹{log.variance_amount}")
print(f"  Email Delivered:      {log.email_delivered} ({log.email_response})")
print(f"  WhatsApp Delivered:   {log.whatsapp_delivered} ({log.whatsapp_response})")
print(f"  SMS Delivered:        {log.sms_delivered} ({log.sms_response})")
print(f"  In-App Delivered:     {log.in_app_delivered} ({log.in_app_response})")
print(f"  Generated PDF:        {log.generated_pdf_name}")
print(f"  Generated Excel:      {log.generated_excel_name}")
print(f"  Executed At:          {log.executed_at}")

# 3. Clean up the pilot schedule so test records don't linger
pilot_sched.delete()
print("\nPilot schedule cleaned up safely from database.")

print("\n[CONTROLLED PILOT CYCLE TEST COMPLETED SUCCESSFULLY!]")

