import sys
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'

import django
django.setup()

from payments.services.crypto import encrypt_gateway_credentials, decrypt_gateway_credentials, mask_secret

c = {'key_id': 'rzp_test_9999', 'key_secret': 'super_secret_key'}
enc = encrypt_gateway_credentials(c)
print('Encrypted token len:', len(enc))
dec = decrypt_gateway_credentials(enc)
print('Decrypted keys match:', dec == c)
print('Masked key:', mask_secret(c['key_id']))
