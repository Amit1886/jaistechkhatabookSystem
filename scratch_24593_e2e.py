import json
import subprocess
import sys
from playwright.sync_api import sync_playwright


def db(code):
    cmd = [
        sys.executable,
        "-c",
        f"import os, json, django; os.environ['DJANGO_SETTINGS_MODULE']='khatapro.local_ui_test_settings'; django.setup(); {code}",
    ]
    return subprocess.check_output(cmd, text=True).strip()


setup_info = json.loads(
    db(
        "from decimal import Decimal; from django.contrib.auth import get_user_model; from django.utils import timezone; "
        "from commerce.models import DeliveryChallan, DeliveryChallanItem, Order, OrderItem, Product, Stock, Warehouse; "
        "from khataapp.models import Party; U=get_user_model(); admin=U.objects.get(username='local_ui_admin'); "
        "p=Party.objects.filter(owner=admin).first(); wh=Warehouse.objects.first() or Warehouse.objects.create(name='E2E_WH'); "
        "prod=Product.objects.filter(owner=admin).first(); st,_=Stock.objects.get_or_create(product=prod, warehouse=wh, defaults={'quantity':20}); "
        "oq,ot=st.quantity,str(st.in_transit_quantity); "
        "(setattr(st,'quantity',20) or st.save()) if st.quantity<5 else None; "
        "o=Order.objects.create(owner=admin,party=p,warehouse=wh); oi=OrderItem.objects.create(order=o,product=prod,qty=Decimal('3.00'),price=Decimal('100.00'),warehouse=wh); "
        "ch=DeliveryChallan.objects.create(owner=admin,party=p,sales_order=o,challan_number='DC-E2E-24593',challan_date=timezone.localdate(),status='draft'); "
        "DeliveryChallanItem.objects.create(challan=ch,product=prod,description=prod.name,dispatched_qty=Decimal('3.00'),source_order_item=oi); "
        "print(json.dumps({'ch_id':ch.id,'o_id':o.id,'oi_id':oi.id,'st_id':st.id,'oq':oq,'ot':ot}))"
    )
)

out = {}
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        ctx = b.new_context(viewport={"width": 1280, "height": 800})
        pg = ctx.new_page()
        errs = []
        reqs = []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("response", lambda r: reqs.append((r.url, r.status)) if r.status >= 400 else None)

        pg.goto("http://127.0.0.1:8766/accounts/login/", wait_until="domcontentloaded")
        pg.locator("input[type=text], input[name=username], input[name=login]").first.fill("local_ui_admin")
        pg.locator("input[type=password]").first.fill("LocalUIAdmin!2026")
        pg.locator("button[type=submit]").first.click()
        pg.wait_for_load_state("domcontentloaded")

        r = pg.goto(f"http://127.0.0.1:8766/commerce/challans/{setup_info['ch_id']}/", wait_until="domcontentloaded")
        out["detail_status"] = r.status if r else None
        csrf = next((c["value"] for c in ctx.cookies() if c["name"] == "csrftoken"), "")

        ctx.request.post(f"http://127.0.0.1:8766/commerce/challans/{setup_info['ch_id']}/issue/", headers={"X-CSRFToken": csrf})
        pg.reload(wait_until="domcontentloaded")
        out["after_issue"] = json.loads(
            db(
                f"from commerce.models import DeliveryChallan, Stock, StockEntry; "
                f"ch=DeliveryChallan.objects.get(id={setup_info['ch_id']}); st=Stock.objects.get(id={setup_info['st_id']}); "
                f"print(json.dumps({{'status':ch.status,'qty':st.quantity,'transit':str(st.in_transit_quantity),'entries':StockEntry.objects.filter(challan=ch).count()}}))"
            )
        )

        ctx.request.post(f"http://127.0.0.1:8766/commerce/challans/{setup_info['ch_id']}/issue/", headers={"X-CSRFToken": csrf})
        out["dup_issue_entries"] = int(db(f"from commerce.models import StockEntry; print(StockEntry.objects.filter(challan_id={setup_info['ch_id']}).count())"))

        ctx.request.post(f"http://127.0.0.1:8766/commerce/challans/{setup_info['ch_id']}/cancel/", headers={"X-CSRFToken": csrf})
        pg.reload(wait_until="domcontentloaded")
        out["after_cancel"] = json.loads(
            db(
                f"from commerce.models import DeliveryChallan, Stock, StockEntry; "
                f"ch=DeliveryChallan.objects.get(id={setup_info['ch_id']}); st=Stock.objects.get(id={setup_info['st_id']}); "
                f"print(json.dumps({{'status':ch.status,'qty':st.quantity,'transit':str(st.in_transit_quantity),'entries':StockEntry.objects.filter(challan=ch).count()}}))"
            )
        )

        vp = {}
        for w, h in [(1280, 800), (768, 1024), (390, 844)]:
            pg.set_viewport_size({"width": w, "height": h})
            vp[f"{w}x{h}"] = pg.locator("body").is_visible()
        out["responsive"] = vp
        out["console_errors"] = errs
        out["failed_reqs"] = reqs
        b.close()
finally:
    db(
        f"from decimal import Decimal; from commerce.models import DeliveryChallan, Order, OrderItem, Stock, StockEntry; "
        f"StockEntry.objects.filter(challan_id={setup_info['ch_id']}).delete(); "
        f"DeliveryChallan.objects.filter(id={setup_info['ch_id']}).delete(); "
        f"OrderItem.objects.filter(id={setup_info['oi_id']}).delete(); "
        f"Order.objects.filter(id={setup_info['o_id']}).delete(); "
        f"Stock.objects.filter(id={setup_info['st_id']}).update(quantity={setup_info['oq']}, in_transit_quantity=Decimal('{setup_info['ot']}'))"
    )

print(json.dumps(out, indent=2))
