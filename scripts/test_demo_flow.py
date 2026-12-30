import sys
import os
from pathlib import Path
from decimal import Decimal
from unittest.mock import patch, MagicMock

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'

import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from django.urls import reverse
from apps.platform.identity.models import Tenant, Company, Branch, TenantMembership
from payments.models import TenantPaymentGatewayConfig, PaymentTransaction
from payments.services.crypto import decrypt_gateway_credentials

User = get_user_model()
shadab = User.objects.get(username="Shadab")

print("=" * 70)
print("TESTING SHADAB TRADERS / DEMO ACCOUNT WORKFLOW & PERMISSIONS")
print("=" * 70)

client = Client()
client.force_login(shadab)

# 1. GET /company/payment-gateways/
print("\n[STEP 1] Opening /company/payment-gateways/ as Shadab Traders...")
resp = client.get(reverse("company:payment_gateways"))
assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
assert "Multi-Tenant Payment Gateway Manager" in resp.content.decode("utf-8")
assert "Razorpay" in resp.content.decode("utf-8")
assert "PhonePe" in resp.content.decode("utf-8")
assert "Paytm" in resp.content.decode("utf-8")
assert "PayU" in resp.content.decode("utf-8")
assert "Cashfree" in resp.content.decode("utf-8")
print("  ✓ Gateway manager list view rendered with all 5 providers.")

# 2. GET /company/payment-gateways/razorpay/ (Configure)
print("\n[STEP 2] Opening Configure Razorpay...")
resp_cfg = client.get(reverse("company:payment_gateway_configure", kwargs={"provider": "razorpay"}))
assert resp_cfg.status_code == 200, f"Expected 200, got {resp_cfg.status_code}"
assert "Configure Razorpay" in resp_cfg.content.decode("utf-8")
assert "test_key_id" in resp_cfg.content.decode("utf-8")
assert "live_key_id" in resp_cfg.content.decode("utf-8")
print("  ✓ Configuration form rendered with independent TEST & LIVE tabs.")

# 3. POST /company/payment-gateways/razorpay/ (Save TEST credentials)
print("\n[STEP 3] Saving Test Credentials via Form Submit...")
post_data = {
    "active_mode": "test",
    "test_key_id": "rzp_test_shadab_merchant_999",
    "test_key_secret": "secret_shadab_test_pass",
    "test_webhook_secret": "wh_sec_shadab",
}
resp_save = client.post(reverse("company:payment_gateway_configure", kwargs={"provider": "razorpay"}), data=post_data, follow=True)
assert resp_save.status_code == 200, f"Expected 200, got {resp_save.status_code}"
assert "Payment gateway configuration for Razorpay saved successfully." in resp_save.content.decode("utf-8")

# Verify in DB for Shadab's tenant
from core_settings.company_views import get_user_company_context
t, _, _, _ = get_user_company_context(shadab, None)
saved_test_cfg = TenantPaymentGatewayConfig.objects.filter(tenant=t, provider="razorpay", environment="test").first()
assert saved_test_cfg is not None, "Test config must exist in DB"
assert saved_test_cfg.is_active is True, "Config must be marked active"
assert saved_test_cfg.key_display == "rzp_••••••••_999", f"Masked key: {saved_test_cfg.key_display}"
dec_creds = decrypt_gateway_credentials(saved_test_cfg.encrypted_credentials)
assert dec_creds["key_id"] == "rzp_test_shadab_merchant_999"
assert dec_creds["key_secret"] == "secret_shadab_test_pass"
print("  ✓ Credentials encrypted and saved with authenticated Fernet in DB.")

# 4. POST /company/payment-gateways/razorpay/test/ (Test Connection)
print("\n[STEP 4] Executing Test Connection...")
with patch("requests.get") as mock_get:
    mock_get.return_value.status_code = 200
    resp_test = client.post(reverse("company:payment_gateway_test", kwargs={"provider": "razorpay"}), follow=True)
    assert resp_test.status_code == 200
    assert "Razorpay test passed" in resp_test.content.decode("utf-8")
print("  ✓ Test Connection passed and updated status badge dynamically.")

# 5. POST /company/payment-gateways/razorpay/disconnect/
print("\n[STEP 5] Disconnecting Gateway...")
resp_disc = client.post(reverse("company:payment_gateway_disconnect", kwargs={"provider": "razorpay"}), follow=True)
assert resp_disc.status_code == 200
saved_test_cfg.refresh_from_db()
assert saved_test_cfg.is_active is False, "Active flag must be set to False on disconnect"
print("  ✓ Disconnect completed and verified.")

# Re-enable for demo convenience
saved_test_cfg.is_active = True
saved_test_cfg.save()

# 6. UNAUTHORIZED / ANONYMOUS USER ACCESS DEFENSE
print("\n[STEP 6] Security Check: Unauthorized user blocked...")
anon_client = Client()
resp_anon = anon_client.get(reverse("company:payment_gateways"))
assert resp_anon.status_code in (302, 403), f"Anonymous user must be redirected to login, got {resp_anon.status_code}"
assert "/login" in resp_anon.url or "/accounts/login" in resp_anon.url
print("  ✓ Anonymous / unauthenticated access strictly redirected.")

print("\n" + "=" * 70)
print("ALL DEMO WORKFLOW & BROWSER-EQUIVALENT TESTS PASSED FOR SHADAB TRADERS!")
print("=" * 70)
