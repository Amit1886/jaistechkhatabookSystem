import json
import subprocess
import sys
from playwright.sync_api import sync_playwright


def db(c):
    return subprocess.check_output(
        [
            sys.executable,
            "-c",
            f"import os,json,django;os.environ['DJANGO_SETTINGS_MODULE']='khatapro.local_ui_test_settings';django.setup();{c}",
        ],
        text=True,
    ).strip()


setup = json.loads(
    db(
        "from datetime import timedelta\n"
        "from django.contrib.auth import get_user_model\n"
        "from django.utils import timezone\n"
        "from apps.platform.identity.models import Tenant, Company, TenantMembership\n"
        "from billing.models import Subscription\n"
        "U=get_user_model()\n"
        "admin=U.objects.get(username='local_ui_admin')\n"
        "sub=Subscription.objects.filter(user=admin,status='active').first()\n"
        "mem=TenantMembership.objects.filter(user=admin,is_active=True).first()\n"
        "uB,_=U.objects.get_or_create(username='ub_24645',defaults={'email':'ub24645@example.com','parent':admin,'role':'staff'})\n"
        "uB.parent=admin; uB.set_password('TmpPass!24645'); uB.save()\n"
        "if mem: TenantMembership.objects.get_or_create(user=uB,tenant=mem.tenant,company=mem.company,defaults={'is_owner':False,'is_active':True})\n"
        "if sub: Subscription.objects.update_or_create(user=uB,defaults={'plan':sub.plan,'status':'active','start_date':timezone.now(),'end_date':timezone.now()+timedelta(days=30)})\n"
        "print(json.dumps({'ub_id':uB.id}))"
    )
)

out = {"console_errors_a": [], "console_errors_b": [], "ws_frames_b": []}
ch_id = None
try:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctxA = browser.new_context(viewport={"width": 1280, "height": 800})
        ctxB = browser.new_context(viewport={"width": 1280, "height": 800})
        pgA = ctxA.new_page()
        pgB = ctxB.new_page()
        pgA.on("console", lambda m: out["console_errors_a"].append(m.text) if m.type == "error" else None)
        pgB.on("console", lambda m: out["console_errors_b"].append(m.text) if m.type == "error" else None)
        pgB.on("websocket", lambda ws: ws.on("framereceived", lambda f: out["ws_frames_b"].append(str(f)[:120])))

        # Login A
        pgA.goto("http://127.0.0.1:8766/accounts/login/", wait_until="domcontentloaded")
        pgA.locator("input[type=text],input[name=username],input[name=login]").first.fill("local_ui_admin")
        pgA.locator("input[type=password]").first.fill("LocalUIAdmin!2026")
        pgA.locator("button[type=submit]").first.click()
        pgA.wait_for_load_state("domcontentloaded")

        # Login B
        pgB.goto("http://127.0.0.1:8766/accounts/login/", wait_until="domcontentloaded")
        pgB.locator("input[type=text],input[name=username],input[name=login]").first.fill("ub_24645")
        pgB.locator("input[type=password]").first.fill("TmpPass!24645")
        pgB.locator("button[type=submit]").first.click()
        pgB.wait_for_load_state("domcontentloaded")

        # A starts Direct Chat with B
        pgA.goto("http://127.0.0.1:8766/company/communication/", wait_until="domcontentloaded")
        pgA.locator('[data-bs-target="#newDirectChatModal"]').first.click()
        pgA.wait_for_timeout(300)
        pgA.locator(f'input[name="target_user_id"][value="{setup["ub_id"]}"]').first.check()
        pgA.locator('#newDirectChatModal button[type="submit"]').first.click()
        pgA.wait_for_load_state("domcontentloaded")
        out["url_a"] = pgA.url
        if "channel_id=" in pgA.url:
            ch_id = pgA.url.split("channel_id=")[1].split("&")[0]
            pgB.goto(f"http://127.0.0.1:8766/company/communication/?channel_id={ch_id}", wait_until="domcontentloaded")
            pgB.wait_for_timeout(500)

            # A sends message via composer
            msg_input = pgA.locator('textarea[name="message"], input[name="message"]').first
            if msg_input.count() > 0:
                msg_input.fill("Hello_WS_24645")
                pgA.locator('form[action*="send"] button[type="submit"]').first.click()
                pgA.wait_for_timeout(1200)
                out["b_has_msg_live"] = "Hello_WS_24645" in pgB.content()
                pgB.reload(wait_until="domcontentloaded")
                out["b_has_msg_reload"] = "Hello_WS_24645" in pgB.content()

        pgA.screenshot(path=r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09\comm_24645_direct_a.png", full_page=False)
        pgB.screenshot(path=r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09\comm_24645_direct_b.png", full_page=False)
        browser.close()
finally:
    db(
        f"from django.contrib.auth import get_user_model\n"
        f"from apps.platform.identity.models import TenantMembership\n"
        f"from billing.models import Subscription\n"
        f"from apps.platform.workforce.models import TeamChannel, TeamMessage\n"
        f"if '{ch_id}': TeamMessage.objects.filter(channel_id='{ch_id}').delete(); TeamChannel.objects.filter(id='{ch_id}').delete()\n"
        f"Subscription.objects.filter(user_id={setup['ub_id']}).delete()\n"
        f"TenantMembership.objects.filter(user_id={setup['ub_id']}).delete()\n"
        f"get_user_model().objects.filter(id={setup['ub_id']}).delete()"
    )

print(json.dumps(out, indent=2))
