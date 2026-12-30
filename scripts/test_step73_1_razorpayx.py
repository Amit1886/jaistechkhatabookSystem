import os, sys, django
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
django.setup()

import hmac, hashlib
from payments.services.adapters.razorpayx_adapter import RazorpayXAdapter

print("Testing RazorpayXAdapter mock and validation...")
adapter = RazorpayXAdapter({
    "key_id": "rzp_test_mock123",
    "key_secret": "secret_mock_xyz",
    "account_number": "23232300445566",
    "webhook_secret": "whsec_test_abc123"
}, is_test_mode=True)

test_body = b'{"entity":"payout","event":"payout.processed"}'
valid_sig = hmac.new(b"whsec_test_abc123", test_body, hashlib.sha256).hexdigest()
assert adapter.verify_webhook_signature(test_body, valid_sig) == True
assert adapter.verify_webhook_signature(test_body, "invalid_sig") == False
print("Webhook signature validation test: PASSED")

# Test missing credentials check
res_ok, res_msg = adapter.test_credentials()
print(f"Test Credentials result: ok={res_ok}, msg={res_msg}")
print("RazorpayXAdapter tests PASSED successfully!")

