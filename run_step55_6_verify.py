import os
import sys
import json
import sqlite3
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
REPO_DIR = r"c:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
sys.path.insert(0, REPO_DIR)
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from commerce.models import Invoice, Order, Quotation
from khataapp.models import Transaction, Party
from printer_config.models import PrintTemplate, UserPrintTemplate, PrintDocumentType, PrinterConfig
from printer_config.services.layout_engine import route_device_output

User = get_user_model()


def get_counts():
    return {
        "invoices": Invoice.objects.count(),
        "transactions": Transaction.objects.count(),
        "quotations": Quotation.objects.count(),
        "orders": Order.objects.count(),
        "parties": Party.objects.count(),
        "print_templates": PrintTemplate.objects.count(),
        "user_print_templates": UserPrintTemplate.objects.count(),
    }


def main():
    before = get_counts()

    inv153 = Invoice.objects.select_related("order__owner").get(id=153)
    txn88 = Transaction.objects.select_related("party__owner").get(id=88)
    q6 = Quotation.objects.select_related("created_by").get(id=6)
    admin_user = User.objects.get(username="admin")

    # 1. Designer -> Receipt #88 HTML & PDF
    t_owner = txn88.party.owner
    orig_upt = UserPrintTemplate.objects.filter(user=t_owner, document_type=PrintDocumentType.RECEIPT).first()
    orig_tid = orig_upt.template_id if orig_upt else None

    c_t = Client()
    c_t.force_login(t_owner)
    r_save = c_t.post(
        "/settings/template-designer/",
        data=json.dumps({
            "category": "receipt", "paper_size": "a4", "is_landscape": False,
            "elements": [{"id": "el_h", "type": "heading", "fontSize": 25, "color": "#1e3a8a"}],
        }),
        content_type="application/json",
    )
    r_rec_html = c_t.get(f"/ledger/receipt/?reference_type=khataapp.Transaction&reference_id={txn88.id}")
    r_rec_pdf = c_t.get(f"/ledger/receipt/?reference_type=khataapp.Transaction&reference_id={txn88.id}&format=pdf")
    rec_synced = "font-size: 25px !important" in r_rec_html.content.decode("utf-8", errors="replace")

    if orig_tid:
        UserPrintTemplate.objects.filter(user=t_owner, document_type=PrintDocumentType.RECEIPT).update(template_id=orig_tid)
    else:
        UserPrintTemplate.objects.filter(user=t_owner, document_type=PrintDocumentType.RECEIPT).delete()
    PrintTemplate.objects.filter(slug=f"studio-u{t_owner.id}-receipt").delete()

    # 2. Invoice #153 & Quotation #6
    c_i = Client()
    c_i.force_login(inv153.order.owner)
    inv_ok = (
        c_i.get(f"/commerce/invoices/{inv153.id}/print/").status_code == 200
        and c_i.get(f"/commerce/invoices/{inv153.id}/print/?format=pdf").content.startswith(b"%PDF-")
    )

    c_q = Client()
    c_q.force_login(q6.created_by)
    q_ok = (
        c_q.get(f"/commerce/quotations/{q6.id}/print/").status_code == 200
        and c_q.get(f"/commerce/quotations/{q6.id}/print/?format=pdf").content.startswith(b"%PDF-")
    )

    # 3. Channel & Device Routing
    a4_pc = PrinterConfig(printer_type=PrinterConfig.PrinterType.A4)
    routing_ok = (
        route_device_output("invoice", "office", printer_config=a4_pc)["paper_size"] == "a4"
        and route_device_output("receipt", "pos", printer_config=a4_pc)["printer_mismatch_rejected"] is True
        and route_device_output("receipt", "selfcheckout", printer_config=None)["paper_size"] == "thermal_58"
    )

    # 4. Tenant isolation
    c_a = Client()
    c_a.force_login(admin_user)
    tenant_denied = c_a.get(f"/commerce/invoices/{inv153.id}/print/").status_code == 404

    after = get_counts()
    conn = sqlite3.connect(os.path.join(REPO_DIR, "db.sqlite3"))
    integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    conn.close()

    print("STEP55_6_RESULTS=" + json.dumps({
        "save_ok": r_save.status_code == 200,
        "rec_html_synced": rec_synced,
        "rec_pdf_ok": r_rec_pdf.status_code == 200 and r_rec_pdf.content.startswith(b"%PDF-"),
        "inv153_ok": inv_ok,
        "q6_ok": q_ok,
        "routing_ok": routing_ok,
        "tenant_denied_404": tenant_denied,
        "counts_match": before == after,
        "before": before,
        "after": after,
        "db_integrity": integrity,
    }, indent=2))


if __name__ == "__main__":
    main()
