#!/bin/bash
# =========================================================================
# Billentra ERP / JaisTech - Daily Supplier Payment Reminder Scheduler Script
# Suitable for Linux crontab / systemd timers
# Example crontab entry (Runs daily at 09:00 AM IST):
# 0 9 * * * /path/to/jaistechkhatabookSystem/scripts/run_daily_supplier_reminders.sh >> /var/log/billentra_reminders.log 2>&1
# =========================================================================

set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export LIGHTWEIGHT_DEPLOYMENT="True"
export DJANGO_SETTINGS_MODULE="khatapro.settings"

echo "[$(date '+%Y-%m-%d %H:%M:%S')] Starting Billentra Automated Daily Supplier Reminders..."

if [ -f "$SCRIPT_DIR/.venv/bin/python" ]; then
    "$SCRIPT_DIR/.venv/bin/python" "$SCRIPT_DIR/manage.py" run_daily_supplier_reminders "$@"
else
    python3 "$SCRIPT_DIR/manage.py" run_daily_supplier_reminders "$@"
fi

echo "[$(date '+%Y-%m-%d %H:%M:%S')] Task Completed Successfully."
