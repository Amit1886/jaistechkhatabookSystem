import sys, os, io
from pathlib import Path

BASE_DIR = Path('jaistechkhatabookSystem').resolve()
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
import django
django.setup()

from django.test import RequestFactory
from django.contrib.sessions.middleware import SessionMiddleware
from django.contrib.messages.middleware import MessageMiddleware
from django.contrib.auth import get_user_model
from django.utils import translation
import pypdf

from commerce.views import sales_voucher_print, invoice_print
from portal.views import portal_invoice_pdf, payment_link_invoice_pdf
from portal.models import PortalUser, PaymentLink
from commerce.models import Invoice

User = get_user_model()
shadab = User.objects.get(id=1)
factory = RequestFactory()

def extract_pdf_text(pdf_bytes):
    reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
    text = ""
    for page in reader.pages:
        text += page.extract_text() or ""
    return text

print("==================================================")
print("INCREMENT 4: PDF CONTENT & TEXT EXTRACTION AUDIT")
print("==================================================")

locales = ['en', 'hi', 'mr', 'gu']

# 1. Sales Voucher #9
print("\n--- 1. Sales Voucher #9 PDF ---")
for loc in locales:
    translation.activate(loc)
    req = factory.get('/commerce/sales/voucher/9/print/?format=pdf')
    req.user = shadab
    SessionMiddleware(lambda r: None).process_request(req)
    MessageMiddleware(lambda r: None).process_request(req)
    req.session.save()
    resp = sales_voucher_print(req, invoice_no=9)
    assert resp.status_code == 200
    pdf_text = extract_pdf_text(resp.content)
    print(f"[{loc}]: bytes={len(resp.content)}, extracted_chars={len(pdf_text)}")
    print(f"       snippet: {pdf_text[:80].strip()!r}")

# 2. Commerce Invoice #2
print("\n--- 2. Commerce Invoice #2 PDF ---")
for loc in locales:
    translation.activate(loc)
    req = factory.get('/commerce/invoices/2/print/?format=pdf')
    req.user = shadab
    SessionMiddleware(lambda r: None).process_request(req)
    MessageMiddleware(lambda r: None).process_request(req)
    req.session.save()
    resp = invoice_print(req, invoice_id=2)
    assert resp.status_code == 200
    pdf_text = extract_pdf_text(resp.content)
    print(f"[{loc}]: bytes={len(resp.content)}, extracted_chars={len(pdf_text)}")
    print(f"       snippet: {pdf_text[:80].strip()!r}")

# 3. Portal Invoice #142
print("\n--- 3. Portal Invoice #142 PDF ---")
pu = PortalUser.objects.get(id=5)
pu.must_change_password = False
inv = Invoice.objects.filter(order__owner=pu.owner, order__party=pu.party).first()
import portal.decorators
portal.decorators.get_portal_user_from_session = lambda r: pu

for loc in locales:
    translation.activate(loc)
    req = factory.get(f'/portal/invoices/{inv.id}/pdf/')
    SessionMiddleware(lambda r: None).process_request(req)
    MessageMiddleware(lambda r: None).process_request(req)
    req.session['portal_user_id'] = pu.id
    req.session.save()
    resp = portal_invoice_pdf(req, invoice_id=inv.id)
    assert resp.status_code == 200
    pdf_text = extract_pdf_text(resp.content)
    print(f"[{loc}]: bytes={len(resp.content)}, extracted_chars={len(pdf_text)}")
    print(f"       snippet: {pdf_text[:80].strip()!r}")

# 4. Payment Link PDF
print("\n--- 4. Payment Link PDF ---")
link = PaymentLink.objects.first()
token = link.token
for loc in locales:
    translation.activate(loc)
    req = factory.get(f'/portal/pay/{token}/invoice.pdf')
    SessionMiddleware(lambda r: None).process_request(req)
    MessageMiddleware(lambda r: None).process_request(req)
    resp = payment_link_invoice_pdf(req, token=token)
    assert resp.status_code == 200
    pdf_text = extract_pdf_text(resp.content)
    print(f"[{loc}]: bytes={len(resp.content)}, extracted_chars={len(pdf_text)}")
    print(f"       snippet: {pdf_text[:80].strip()!r}")

