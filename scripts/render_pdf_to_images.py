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
import fitz  # PyMuPDF

from commerce.views import sales_voucher_print, invoice_print
from portal.views import portal_invoice_pdf, payment_link_invoice_pdf
from portal.models import PortalUser, PaymentLink
from commerce.models import Invoice

User = get_user_model()
shadab = User.objects.get(id=1)
factory = RequestFactory()

pu = PortalUser.objects.get(id=5)
pu.must_change_password = False
inv = Invoice.objects.filter(order__owner=pu.owner, order__party=pu.party).first()
import portal.decorators
portal.decorators.get_portal_user_from_session = lambda r: pu

link = PaymentLink.objects.first()
token = link.token

docs = [
    ('sales_voucher_9', sales_voucher_print, '/commerce/sales/voucher/9/print/?format=pdf', {'invoice_no': 9}, shadab),
    ('commerce_invoice_2', invoice_print, '/commerce/invoices/2/print/?format=pdf', {'invoice_id': 2}, shadab),
    ('portal_invoice_142', portal_invoice_pdf, f'/portal/invoices/{inv.id}/pdf/', {'invoice_id': inv.id}, None),
    ('payment_link_pdf', payment_link_invoice_pdf, f'/portal/pay/{token}/invoice.pdf', {'token': token}, None),
]

locales = ['en', 'hi', 'mr', 'gu']
img_dir = Path('jaistechkhatabookSystem/reports/phase13d16/increment5/pdf_renders')
img_dir.mkdir(parents=True, exist_ok=True)

print("=== INCREMENT 5: RENDER PDF PAGES TO IMAGES & VISUAL AUDIT ===")

for doc_name, view_func, url, kwargs, user in docs:
    print(f"\nDocument: {doc_name}")
    for loc in locales:
        translation.activate(loc)
        req = factory.get(url)
        if user:
            req.user = user
        SessionMiddleware(lambda r: None).process_request(req)
        MessageMiddleware(lambda r: None).process_request(req)
        if 'portal' in doc_name:
            req.session['portal_user_id'] = pu.id
        req.session.save()
        resp = view_func(req, **kwargs)
        assert resp.status_code == 200, f"Failed {doc_name} {loc}: {resp.status_code}"
        
        # Open PDF via PyMuPDF
        doc = fitz.open(stream=resp.content, filetype="pdf")
        page_count = len(doc)
        page0 = doc[0]
        pix = page0.get_pixmap(dpi=150)
        img_path = img_dir / f"{doc_name}_{loc}_p1.png"
        pix.save(str(img_path))
        
        # Inspect page text and bbox
        text_len = len(page0.get_text())
        print(f"  [{loc}]: pages={page_count}, pixmap_dim={pix.width}x{pix.height}, extracted_len={text_len}, saved={img_path.name}")

