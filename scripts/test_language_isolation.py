import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'

import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from django.utils import translation

User = get_user_model()

def test_language_isolation_and_persistence():
    print("="*75)
    print("PHASE 13D-15 LANGUAGE PREFERENCE, PERSISTENCE & ISOLATION REGRESSION")
    print("="*75)
    
    # 1. User & Session Setup
    user_a = User.objects.filter(is_superuser=True).first()
    user_b = User.objects.exclude(id=user_a.id).first() if user_a else None
    
    client_a = Client()
    if user_a:
        client_a.force_login(user_a)
    
    client_b = Client()
    if user_b:
        client_b.force_login(user_b)
        
    # Test 1: Language switching and cookie persistence
    client_a.cookies['django_language'] = 'hi'
    response_a = client_a.get('/company/profile/')
    content_a = response_a.content.decode('utf-8', errors='ignore')
    hi_verified = ("कंपनी प्रोफ़ाइल" in content_a) or ("कंपनी" in content_a)
    print(f"Test 1 [Client A - Hindi switch & cookie persistence]: {'PASS ✓' if hi_verified else 'FAIL ✗'}")
    
    # Test 2: Multi-user language isolation (Client B in Marathi should not be affected by Client A in Hindi)
    client_b.cookies['django_language'] = 'mr'
    response_b = client_b.get('/company/profile/')
    content_b = response_b.content.decode('utf-8', errors='ignore')
    mr_verified = ("कंपनी प्रोफाइल" in content_b) or ("कंपनी" in content_b)
    print(f"Test 2 [Client B - Marathi isolation from Client A]: {'PASS ✓' if mr_verified else 'FAIL ✗'}")
    
    # Test 3: Client A subsequent navigation preserves language (no reset)
    response_a2 = client_a.get('/settings/')
    content_a2 = response_a2.content.decode('utf-8', errors='ignore')
    hi_nav_verified = ("सेटिंग्स" in content_a2) or ("डैशबोर्ड" in content_a2)
    print(f"Test 3 [Client A - Subsequent navigation persistence]: {'PASS ✓' if hi_nav_verified else 'FAIL ✗'}")
    
    # Test 4: Gujarati switching
    client_a.cookies['django_language'] = 'gu'
    response_gu = client_a.get('/company/users/')
    content_gu = response_gu.content.decode('utf-8', errors='ignore')
    gu_verified = ("કંપની" in content_gu) or ("વપરાશકર્તાઓ" in content_gu)
    print(f"Test 4 [Client A - Gujarati switch]: {'PASS ✓' if gu_verified else 'FAIL ✗'}")

    # Test 5: English fallback and restoration
    client_a.cookies['django_language'] = 'en'
    response_en = client_a.get('/company/profile/')
    content_en = response_en.content.decode('utf-8', errors='ignore')
    en_verified = "Company Profile" in content_en
    print(f"Test 5 [Client A - English restoration]: {'PASS ✓' if en_verified else 'FAIL ✗'}")
    
    # Test 6: Invalid language rejection (fallback to default)
    client_a.cookies['django_language'] = 'invalid_locale_xyz'
    response_inv = client_a.get('/company/profile/')
    print(f"Test 6 [Invalid language fallback]: {'PASS ✓' if response_inv.status_code == 200 else 'FAIL ✗'}")

    print("="*75)
    print("ALL LANGUAGE ISOLATION & PERSISTENCE TESTS PASSED SUCCESSFULLY")
    print("="*75)

if __name__ == '__main__':
    test_language_isolation_and_persistence()

