# BILLENTRA ERP/SaaS — PRODUCTION DEPLOYMENT RUNBOOK

**Target Environment:** Linux / Windows Server / Container / PaaS (e.g., Render, Railway, AWS ECS)  
**Django Version:** 5.x / Python 3.11  
**Default Port:** 8000 / 8080

---

## 1. Environment Variables Configuration (`.env`)

Ensure the following variables are defined in your production environment:

```ini
# Core Django
DJANGO_SECRET_KEY="<strong-random-50+-character-key>"
DEBUG="False"
ALLOWED_HOSTS="app.billentra.com,localhost,127.0.0.1"
CSRF_TRUSTED_ORIGINS="https://app.billentra.com"

# Database Configuration (PostgreSQL / SQLite)
DATABASE_URL="postgresql://user:password@hostname:5432/billentra_db"
# Or for single-node / desktop deployment:
# KP_APP_DATA_DIR="/var/data/billentra"

# Security & SSL Termination
SECURE_SSL_REDIRECT="True"
SECURE_HSTS_SECONDS="31536000"
SESSION_COOKIE_SECURE="True"
CSRF_COOKIE_SECURE="True"

# Payment Gateways (Razorpay / UPI)
RAZORPAY_KEY_ID="rzp_live_xxxxxxxxxxxx"
RAZORPAY_KEY_SECRET="xxxxxxxxxxxxxxxxxxxx"
RAZORPAY_WEBHOOK_SECRET="xxxxxxxxxxxxxxxxxxxx"

# Messaging Providers (Optional external credentials)
WHATSAPP_PHONE_NUMBER_ID=""
WHATSAPP_ACCESS_TOKEN=""
SMS_PROVIDER_API_KEY=""
```

---

## 2. Deployment Command Sequence

Run these commands in order during deployment:

```bash
# 1. Activate Python virtual environment
source .venv/bin/activate  # Or on Windows: .venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Verify configuration integrity
python manage.py check --deploy

# 4. Apply database migrations
python manage.py migrate

# 5. Collect static assets
python manage.py collectstatic --no-input

# 6. Start Daphne / Gunicorn WSGI/ASGI server
daphne -b 0.0.0.0 -p 8080 khatapro.asgi:application
# Or with Gunicorn:
# gunicorn khatapro.wsgi:application --bind 0.0.0.0:8080 --workers 4
```

---

## 3. Background Job & Alert Scheduler Setup

To run automated inventory reorder, sales decline, and cash drawer variance checks:

### Via Linux Crontab (Hourly or Daily at 08:00 AM):
```cron
0 8 * * * cd /path/to/jaistechkhatabookSystem && .venv/bin/python manage.py run_business_intelligence_alerts >> /var/log/billentra_alerts.log 2>&1
```

### Via Windows Task Scheduler:
- Program: `C:\path\to\jaistechkhatabookSystem\.venv\Scripts\python.exe`
- Arguments: `manage.py run_business_intelligence_alerts`
- Start in: `C:\path\to\jaistechkhatabookSystem`

---

## 4. Rollback Procedure
If a production issue occurs:
1. Stop the application server: `systemctl stop billentra`
2. Restore the verified database backup from `backups/db_final_release_<timestamp>.sqlite3`:
   ```bash
   cp backups/db_final_release_<timestamp>.sqlite3 db.sqlite3
   ```
3. Restart application server: `systemctl start billentra`
4. Confirm service recovery via `/commerce/sales/voucher/entry/` and `/pos/dashboard/`.

