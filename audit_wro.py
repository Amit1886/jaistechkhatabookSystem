import os, sys
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"
import django
django.setup()

from wallet.models import WalletRechargeOrder
print("WalletRechargeOrder sample:")
for wro in WalletRechargeOrder.objects.filter(wallet_id=1)[:3]:
    print(f"  WRO #{wro.id}: order={wro.order_number}, total={wro.total_amount_paise/100:.2f}, status={wro.status}, gateway={wro.gateway_provider}, pay_id={wro.gateway_payment_id}")
