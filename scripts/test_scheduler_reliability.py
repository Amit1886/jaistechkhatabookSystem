import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
import django
django.setup()

import datetime
from django.utils import timezone
from reports.models import ScheduledReportDelivery, ScheduledDeliveryLog
from reports.services.scheduled_delivery_service import is_schedule_due_for_execution, execute_single_delivery_schedule

print("======================================================================")
print("SCHEDULER RELIABILITY & TIMEZONE TEST SUITE")
print("======================================================================")

# 1. Frequency & Due Window Tests across Timezones
sched = ScheduledReportDelivery(
    name="Test Scheduler Schedule",
    frequency=ScheduledReportDelivery.Frequency.DAILY,
    execution_time=datetime.time(8, 0),
    timezone_name="Asia/Kolkata",
    is_active=True,
    last_idempotency_key="",
)

# Test early morning (07:30 IST) -> Should be NOT DUE
dt_early_ist = timezone.make_aware(datetime.datetime(2026, 11, 15, 7, 30))
is_due_early, reason_early = is_schedule_due_for_execution(sched, now=dt_early_ist)
print(f"1. Early Morning (07:30 IST) -> Due: {is_due_early} (Expected: False) | Reason: {reason_early}")
assert is_due_early is False

# Test due time (08:15 IST) -> Should be DUE
dt_due_ist = timezone.make_aware(datetime.datetime(2026, 11, 15, 8, 15))
is_due_time, reason_time = is_schedule_due_for_execution(sched, now=dt_due_ist)
print(f"2. Past Execution Time (08:15 IST) -> Due: {is_due_time} (Expected: True) | Reason: {reason_time}")
assert is_due_time is True

# Test Idempotency: Same period key already executed -> Should be SKIPPED
sched.last_idempotency_key = "daily_20261115"
is_due_idemp, reason_idemp = is_schedule_due_for_execution(sched, now=dt_due_ist)
print(f"3. Idempotency Check (Already run today) -> Due: {is_due_idemp} (Expected: False) | Reason: {reason_idemp}")
assert is_due_idemp is False
sched.last_idempotency_key = ""

# Test Global Timezones: UTC vs New York vs Tokyo
tz_cases = [
    ("UTC", datetime.time(2, 30), datetime.datetime(2026, 11, 15, 2, 0), False),
    ("UTC", datetime.time(2, 30), datetime.datetime(2026, 11, 15, 2, 45), True),
    ("America/New_York", datetime.time(9, 0), datetime.datetime(2026, 11, 15, 13, 30), False), # 08:30 NY time
    ("America/New_York", datetime.time(9, 0), datetime.datetime(2026, 11, 15, 14, 30), True),  # 09:30 NY time
    ("Asia/Tokyo", datetime.time(10, 0), datetime.datetime(2026, 11, 15, 0, 30), False),       # 09:30 Tokyo time
    ("Asia/Tokyo", datetime.time(10, 0), datetime.datetime(2026, 11, 15, 1, 30), True),        # 10:30 Tokyo time
]

for tz_name, exec_time, utc_dt, exp_due in tz_cases:
    sched_tz = ScheduledReportDelivery(
        name=f"Schedule {tz_name}",
        frequency=ScheduledReportDelivery.Frequency.DAILY,
        execution_time=exec_time,
        timezone_name=tz_name,
        is_active=True,
    )
    aware_utc = timezone.make_aware(utc_dt, timezone=datetime.timezone.utc)
    res_due, res_reason = is_schedule_due_for_execution(sched_tz, now=aware_utc)
    print(f"   [TZ Test: {tz_name} at {utc_dt.strftime('%H:%M')} UTC] -> Due: {res_due} (Expected: {exp_due}) | Reason: {res_reason}")
    assert res_due == exp_due, f"Failed TZ test for {tz_name}"

# Test Weekly, Monthly, Quarterly, Half-Yearly, Yearly
sched_weekly = ScheduledReportDelivery(
    name="Weekly Schedule",
    frequency=ScheduledReportDelivery.Frequency.WEEKLY,
    day_of_week=6, # Sunday
    execution_time=datetime.time(8, 0),
    timezone_name="UTC",
    is_active=True,
)
dt_sun = timezone.make_aware(datetime.datetime(2026, 11, 15, 9, 0), timezone=datetime.timezone.utc) # Sunday
dt_mon = timezone.make_aware(datetime.datetime(2026, 11, 16, 9, 0), timezone=datetime.timezone.utc) # Monday
due_sun, _ = is_schedule_due_for_execution(sched_weekly, now=dt_sun)
due_mon, _ = is_schedule_due_for_execution(sched_weekly, now=dt_mon)
print(f"4. Weekly Schedule (Sunday match) -> Sun: {due_sun} (Expected: True), Mon: {due_mon} (Expected: False)")
assert due_sun is True and due_mon is False

print("\n[ALL SCHEDULER RELIABILITY & TIMEZONE TESTS PASSED!]")

