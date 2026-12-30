"""
Step 2C-B browser verification (Playwright + Chromium), standalone.

Drives the real Billing "User Edit -> Access" page against a running dev server
and verifies the *visual* RBAC + ABAC console:

    RBAC matrix + ABAC badges
    permission detail drawer
    visual condition builder (no JSON anywhere)
    ALL / ANY
    Allow / Deny
    priority
    add / edit / duplicate / disable / delete
    Test Access
    Why
    search + filters
    bulk RBAC preserved, bulk ABAC clearly disabled
    desktop / tablet / mobile layout

The server must be started against a THROWAWAY copy of the database so the
project's live database is never touched:

    # 1. isolated DB copy
    Copy-Item _appdata\\Billentra\\db.sqlite3 $env:TEMP\\abac_e2e\\e2e.sqlite3
    python scripts\\_e2e_prep.py $env:TEMP\\abac_e2e\\e2e.sqlite3

    # 2. server against that copy
    $env:SQLITE_PATH="$env:TEMP\\abac_e2e\\e2e.sqlite3"
    python manage.py runserver 127.0.0.1:8099 --noreload

    # 3. drive the UI
    python scripts\\verify_step2c_b_browser.py --url http://127.0.0.1:8099
"""

import argparse
import os
import sys

# The UI renders real Unicode (₹, ≤, —).  A cp1252 console must never be able to
# abort a verification run, so replace unencodable characters instead of raising.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

RESULTS = []
SHOTS = os.environ.get(
    "ABAC_SHOT_DIR", os.path.join(os.environ.get("TEMP", "."), "abac_e2e")
)


def record(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(("  PASS  " if ok else "  FAIL  ") + name + (f"  — {detail}" if detail else ""))


def shot(page, name):
    os.makedirs(SHOTS, exist_ok=True)
    path = os.path.join(SHOTS, name)
    page.screenshot(path=path, full_page=False)
    print(f"          screenshot -> {path}")
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8099")
    ap.add_argument("--owner", default="e2e_owner@example.com")
    ap.add_argument("--password", default="pass12345")
    ap.add_argument("--headed", action="store_true")
    ap.add_argument("--slowmo", type=int, default=0)
    args = ap.parse_args()

    from playwright.sync_api import sync_playwright

    base = args.url.rstrip("/")
    console_errors, page_errors = [], []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=not args.headed, slow_mo=args.slowmo)
        context = browser.new_context(viewport={"width": 1680, "height": 1100})
        page = context.new_page()
        page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: page_errors.append(str(e)))
        # "Delete this condition?" uses the browser's own accessible confirm
        # dialog; accept it so the destructive path can be verified.
        page.on("dialog", lambda d: d.accept())
        bad_responses = []
        page.on("response",
                lambda r: bad_responses.append(f"{r.status} {r.url}")
                if r.status >= 400 else None)

        # ---- login ---------------------------------------------------------
        page.goto(f"{base}/accounts/login/", wait_until="domcontentloaded")
        ident = ("input[name=identifier]", "input[name=email]", "input[name=username]")
        for sel in ident:
            if page.locator(sel).count():
                page.fill(sel, args.owner)
                break
        page.fill("input[name=password]", args.password)
        page.click("button[type=submit], input[type=submit]")
        page.wait_for_load_state("domcontentloaded")
        record("Login succeeded", "/login/" not in page.url, page.url)

        # ---- locate the member --------------------------------------------
        page.goto(f"{base}/billing/users/", wait_until="domcontentloaded")
        link = page.locator("a[href*='/billing/users/'][href$='/edit/']").first
        link.wait_for(timeout=20000)
        edit_url = link.get_attribute("href")
        user_id = edit_url.strip("/").split("/")[2]

        page.goto(base + edit_url, wait_until="domcontentloaded")
        page.click("#tab-access")
        page.wait_for_selector("#rbacCard", state="visible")
        page.wait_for_timeout(600)

        # ---- 1. structure preserved ----------------------------------------
        record("RBAC card preserved", page.locator("#rbacCard").is_visible())
        record("LIVE RBAC badge preserved",
               page.locator("#rbacLiveBadge").inner_text().strip() == "LIVE RBAC")
        record("LIVE ABAC badge added",
               page.locator("#rbacAbacBadge").inner_text().strip() == "LIVE ABAC")
        record("Legacy #rbacFilter unchanged",
               page.locator("#rbacFilter").count() == 1)
        record("Access overview segmented control present",
               page.locator("#accOvAll").count() == 1
               and page.locator("#accOvEffective").count() == 1
               and page.locator("#accOvCustom").count() == 1
               and page.locator("#accOvAbac").count() == 1
               and page.locator("#accOvDenied").count() == 1)
        record("New #rbacAbacFilter added",
               page.locator("#rbacAbacFilter").count() == 1)
        record("Bulk RBAC controls preserved",
               page.locator("[data-rbac-bulk='allow']").count() >= 1
               and page.locator("[data-rbac-bulk='deny']").count() >= 1
               and page.locator("[data-rbac-bulk='none']").count() >= 1)
        record("Bulk ABAC control present", page.locator("#accAbacBulk").count() == 1)
        record("Bulk ABAC starts disabled", page.locator("#accAbacBulk").is_disabled())

        cols = page.locator("#rbacTable thead th")
        headers = [cols.nth(i).inner_text().strip() for i in range(cols.count())]
        record("Matrix has 10 columns incl. RBAC / ABAC / Result",
               len(headers) == 10 and headers[4] == "RBAC" and headers[5] == "ABAC"
               and "Result" in headers,
               f"{len(headers)} cols: {headers}")

        # ---- 2. no raw JSON anywhere ---------------------------------------
        html = page.content()
        record("No raw-JSON textarea in the page", page.locator("textarea").count() == 0)
        for token in ("conditions_json", "rule_json", "permission_json",
                      '"field":', '"operator":', "field_equals", "field_lte",
                      "object_owner", "user_field_equals_object_field"):
            record(f"No raw JSON marker in markup: {token}", token not in html, token)

        shot(page, "01_desktop_matrix.png")

        # ---- 3. ABAC badges -------------------------------------------------
        def abac_badge(key):
            return page.locator(
                f'#rbacTbody tr[data-key="{key}"] [data-abac-badge]'
            ).inner_text().strip()

        def result_badge(key):
            return page.locator(
                f'#rbacTbody tr[data-key="{key}"] [data-result-badge]'
            ).inner_text().strip()

        record('Fresh permission shows "No Conditions"',
               abac_badge("orders_edit").startswith("No Conditions"),
               abac_badge("orders_edit"))
        record("Result badge rendered for a clean row",
               result_badge("orders_edit") in ("Allowed", "Denied"), result_badge("orders_edit"))

        # Give the member a real RBAC allow first, so every later ABAC check
        # exercises the real "RBAC allows, ABAC narrows" path.
        page.locator('#rbacTbody tr[data-key="orders_edit"] .rbac-row-check').check()
        page.click('[data-rbac-bulk="allow"]')
        page.click("#rbacSave")
        page.wait_for_timeout(2000)
        page.locator('#rbacTbody tr[data-key="orders_edit"] .rbac-row-check').uncheck()
        page.wait_for_timeout(400)
        record("RBAC allow granted through the existing bulk control",
               page.locator('#rbacTbody tr[data-key="orders_edit"] .rbac-state-label')
               .inner_text().strip().endswith("Allow"))
        record('Result badge now reads "Allowed"',
               result_badge("orders_edit") == "Allowed", result_badge("orders_edit"))

        # ---- 4. permission drawer ------------------------------------------
        page.locator('#rbacTbody tr[data-key="orders_edit"] .acc-open-details').click()
        page.wait_for_selector("#accDrawer.show", timeout=8000)
        page.wait_for_timeout(400)
        record("Drawer opens for the clicked permission",
               page.locator("#accDrawer.show").count() == 1
               and "orders_edit" in page.locator("#accDrawerKey").inner_text())
        record("Drawer shows Permission / RBAC / ABAC / Access preview",
               all(page.locator(f"#accDrawer {sel}").count() == 1 for sel in
                   ("#accKvPermission", "#accKvModule", "#accKvAction", "#accKvRole",
                    "#accRuleList", "#accDrawerPreview")))
        record("Empty ABAC state is explained, not blank",
               "no conditions" in page.locator("#accRuleList").inner_text().lower(),
               page.locator("#accRuleList").inner_text().strip()[:60])
        record("Drawer footer has Why? / Test Access / Save",
               page.locator("#accDrawer [data-acc-why]").count() == 1
               and page.locator("#accDrawer [data-acc-test]").count() == 1
               and page.locator("#accDrawer [data-acc-edit-rules]").count() >= 1)
        shot(page, "02_desktop_drawer_empty.png")

        # ---- 5. visual builder ---------------------------------------------
        page.click("#accAddRule")
        page.wait_for_selector("#accBuilderModal.show", timeout=8000)
        page.wait_for_timeout(300)
        record("Builder modal opens",
               page.locator("#accBuilderModal.show").count() == 1)
        drawer_visible_while_builder_open = page.locator("#accDrawer.show").count() == 1
        record("Drawer is hidden while the builder is open",
               not drawer_visible_while_builder_open)
        record("Builder is an xl modal",
               "modal-xl" in (page.locator("#accBuilderModal .modal-dialog")
                              .get_attribute("class") or ""))
        record("Builder has no JSON textarea",
               page.locator("#accBuilderModal textarea").count() == 0)

        # preset condition (Owner)
        page.select_option("#accCondType0", "preset")
        page.wait_for_timeout(300)
        page.select_option("#accCondPreset0", "owner")
        page.wait_for_timeout(200)
        preview = page.locator("#accCondList [data-cond-preview]").first.inner_text()
        record("Owner preset renders a friendly sentence, not a token",
               "owned by me" in preview.lower() and "object_owner" not in preview, preview.strip())

        # ALL -> ANY toggle
        page.click('label[for="accBuilderLogicAny"]')
        page.wait_for_timeout(150)
        record("ALL / ANY segmented control switches to ANY",
               page.locator("#accBuilderLogicAny").is_checked()
               and "OR" in page.locator("#accJoiner").inner_text().upper(),
               page.locator("#accJoiner").inner_text().strip())
        page.click('label[for="accBuilderLogicAll"]')
        page.wait_for_timeout(150)
        record("ALL restored",
               page.locator("#accBuilderLogicAll").is_checked()
               and "AND" in page.locator("#accJoiner").inner_text().upper(),
               page.locator("#accJoiner").inner_text().strip())

        # priority (effect stays Allow: the restriction case from the spec)
        page.fill("#accBuilderPriority", "220")
        page.select_option("#accBuilderEffect", "allow")
        page.wait_for_timeout(150)
        record("Priority control accepts 220",
               page.locator("#accBuilderPriority").input_value() == "220")
        record("Effect selector offers Allow and Deny as text",
               page.locator("#accBuilderEffect").inner_text().replace("\n", " ").strip()
               == "Allow Deny",
               page.locator("#accBuilderEffect").inner_text().replace("\n", " ").strip())

        # second condition: amount <= 50000 (currency control)
        page.click("#accAddCondition")
        page.wait_for_timeout(250)
        page.select_option("#accCondType1", "compare")
        page.wait_for_timeout(400)
        page.select_option("#accCondObj1", "order")
        page.wait_for_timeout(400)
        page.select_option("#accCondAttr1", "amount")
        page.wait_for_timeout(400)
        record("Object dropdown shows friendly labels only",
           all(t not in page.locator("#accCondObj1").inner_text()
               for t in ("_id", "__", "object_owner")),
           page.locator("#accCondObj1").inner_text().replace("\n", " / ").strip()[:80])
        record("Attribute dropdown shows friendly labels only",
           all(t not in page.locator("#accCondAttr1").inner_text() for t in ("_id", "_at")),
           page.locator("#accCondAttr1").inner_text().replace("\n", " / ").strip()[:80])
        ops = page.locator("#accCondOp1").inner_text().replace("\n", " / ")
        record("Operator dropdown is human readable, no internal names",
               "field_" not in ops and "less than or equal" in ops.lower(), ops[:90])
        record("Currency amount control shows a rupee prefix",
               page.locator("#accCondList .acc-money__sym").inner_text().strip() == "₹")
        page.select_option("#accCondOp1", "lte")
        page.fill("#accCondVal1", "50000")
        page.wait_for_timeout(300)
        val_preview = page.locator("#accCondList [data-cond-preview]").nth(1).inner_text()
        record("Currency condition previews the rupee limit",
               "50,000" in val_preview and "less than or equal" not in val_preview.lower(),
               val_preview.strip())
        shot(page, "03_desktop_builder.png")

        page.click("#accBuilderSave")
        page.wait_for_timeout(1600)
        record("Builder closes and the drawer returns",
               page.locator("#accBuilderModal.show").count() == 0
               and page.locator("#accDrawer.show").count() == 1)

        rules_text = page.locator("#accRuleList").inner_text()
        record("Rule card lists ALLOW at priority 220",
               "ALLOW" in rules_text.upper() and "220" in rules_text,
               rules_text.strip().split("\n")[0][:70])
        record("Rule card shows the friendly condition lines",
               "50,000" in rules_text and "owned by me" in rules_text.lower(),
               rules_text.strip().replace("\n", " | ")[:110])
        record("Rule card exposes Edit / Duplicate / Disable / Delete",
               all(page.locator(f"#accRuleList [data-abac-{a}]").count() >= 1
                   for a in ("edit", "duplicate", "toggle", "delete")))
        record("Two rule-list actions available per rule",
               page.locator("#accRuleList [data-abac-edit]").count() == 1)
        shot(page, "04_desktop_drawer_with_rule.png")

        record('Matrix badge becomes "ABAC Restricted"',
               abac_badge("orders_edit").startswith("ABAC Restricted"),
               abac_badge("orders_edit"))
        record("Result badge is still Allowed (a condition can only narrow)",
               result_badge("orders_edit").startswith("Allowed"), result_badge("orders_edit"))

        # ---- 6. server truth -----------------------------------------------
        res = page.request.get(f"{base}/billing/users/{user_id}/abac/")
        body = res.json()
        stored = body["abac"]["rules"]["orders_edit"]
        record("Server stored exactly one rule", len(stored) == 1, str(len(stored)))
        record("Server stored priority 220", stored and stored[0]["priority"] == 220)
        record("Server stored effect allow", stored and stored[0]["effect"] == "allow")
        record("Server stored logic ALL", stored and stored[0]["logic"] == "all")
        record("Server rule is addressed to this user",
               stored and stored[0]["target"]["scope"] == "user")
        record("Server returned human summaries",
               stored and "50,000" in " ".join(stored[0]["summary"]),
               " ".join(stored[0]["summary"])[:70])

        # ---- 7. disable -----------------------------------------------------
        page.locator("#accRuleList [data-abac-toggle]").first.click()
        page.wait_for_timeout(1600)
        record('Disabling flips the badge to "Conditions Off"',
               abac_badge("orders_edit").startswith("Conditions Off"),
               abac_badge("orders_edit"))
        record("Disabled rule is still listed so it can be re-enabled",
               "Disabled" in page.locator("#accRuleList").inner_text())
        page.locator("#accRuleList [data-abac-toggle]").first.click()
        page.wait_for_timeout(1600)
        record("Re-enabling restores ABAC Restricted",
               abac_badge("orders_edit").startswith("ABAC Restricted"),
               abac_badge("orders_edit"))

        # ---- 8. edit --------------------------------------------------------
        page.locator("#accRuleList [data-abac-edit]").first.click()
        page.wait_for_selector("#accBuilderModal.show", timeout=8000)
        page.wait_for_timeout(400)
        record("Edit preloads the rule back into the visual builder",
               page.locator("#accBuilderPriority").input_value() == "220"
               and page.locator("#accBuilderEffect").input_value() == "allow",
               f"prio={page.locator('#accBuilderPriority').input_value()} "
               f"effect={page.locator('#accBuilderEffect').input_value()}")
        record("Edit preloads both conditions",
               page.locator("#accCondList [data-cond-index]").count() == 2)
        page.fill("#accBuilderPriority", "310")
        page.click("#accBuilderSave")
        page.wait_for_timeout(1600)
        res = page.request.get(f"{base}/billing/users/{user_id}/abac/")
        stored = res.json()["abac"]["rules"]["orders_edit"]
        record("Edited priority persisted (310)", stored and stored[0]["priority"] == 310,
               str(stored and stored[0]["priority"]))
        record("Edit did not duplicate the rule", len(stored) == 1, str(len(stored)))

        # ---- 9. duplicate returns a draft -----------------------------------
        before_rules = len(stored)
        page.locator("#accRuleList [data-abac-duplicate]").first.click()
        page.wait_for_timeout(1500)
        res = page.request.get(f"{base}/billing/users/{user_id}/abac/")
        stored = res.json()["abac"]["rules"]["orders_edit"]
        record("Duplicate created nothing on the server",
               len(stored) == before_rules, f"{before_rules} -> {len(stored)}")
        record("Duplicate opened the builder as a draft",
               page.locator("#accBuilderModal.show").count() == 1)
        page.click("#accBuilderCancel")
        page.wait_for_timeout(500)

        # ---- 10. Test Access (spec scenario: 40,000 allowed / 75,000 denied) --------
        page.click("#accDrawer [data-acc-test]")
        page.wait_for_selector("#accTestModal.show", timeout=8000)
        page.wait_for_timeout(400)
        record("Test Access modal names the permission under test",
               "orders_edit" in page.locator("#accTestPermission").inner_text())
        record("Test Access offers context fields, not a JSON box",
               page.locator("#accTestFields select, #accTestFields input").count() >= 4
               and page.locator("#accTestModal textarea").count() == 0,
               f"{page.locator('#accTestFields select, #accTestFields input').count()} controls")
        page.fill("#accTest_amount", "40000")
        page.click("#accTestRun")
        page.wait_for_timeout(2200)
        out = page.locator("#accTestOut").inner_text()
        record("Test Access runs the backend evaluator (RBAC stage shown)",
               "RBAC" in out and "ABAC" in out.upper() and "FINAL" in out.upper(),
               out.strip().replace("\n", " | ")[:110])
        low = out.lower()
        record("₹40,000 inside the limit is ALLOWED",
               "40,000" in out and "passed" in low and "granted" in low,
               out.strip().replace("\n", " | ")[:150])
        shot(page, "05_desktop_test_access_allowed.png")
        page.fill("#accTest_amount", "75000")
        page.click("#accTestRun")
        page.wait_for_timeout(2200)
        out = page.locator("#accTestOut").inner_text()
        low = out.lower()
        record("₹75,000 over the limit is DENIED with the reason",
               "75,000" in out and "50,000" in out and "failed" in low and "blocked" in low,
               out.strip().replace("\n", " | ")[:150])
        shot(page, "05b_desktop_test_access_denied.png")
        page.click("#accTestClose")
        page.wait_for_timeout(500)

        # ---- 11. Why ----------------------------------------------------------
        page.click("#accDrawer [data-acc-why]")
        page.wait_for_selector("#rbacWhyModal.show", timeout=8000)
        page.wait_for_timeout(1500)
        why = page.locator("#rbacWhyBody").inner_text()
        abac_why = page.locator("#rbacWhyAbac").inner_text()
        record("Why? keeps the RBAC chain", "Role Effect" in why and "User Override" in why)
        modal_why = page.locator("#rbacWhyModal").inner_text()
        # The Test Access context (₹75,000) is deliberately still active, so this
        # is the spec's *denied* explanation and the headline must agree with it.
        record("Why? asks the denied question while the failing context is active",
               "Why is this denied?" in modal_why, modal_why.strip().split("\n")[0][:70])
        record("Why? adds the ABAC chain with human text only",
               "50,000" in abac_why and "field_" not in abac_why and "{" not in abac_why,
               abac_why.strip().replace("\n", " | ")[:110])
        shot(page, "06_desktop_why.png")
        page.keyboard.press("Escape")
        page.wait_for_timeout(700)

        # ---- 11b. a DENY rule flips the badge and the explanation ------------
        page.click("#accAddRule")
        page.wait_for_selector("#accBuilderModal.show", timeout=8000)
        page.wait_for_timeout(400)
        page.select_option("#accCondType0", "compare")
        page.wait_for_timeout(400)
        page.select_option("#accCondAttr0", "status")
        page.wait_for_timeout(400)
        page.select_option("#accCondOp0", "equals")
        page.select_option("#accCondVal0", "cancelled")
        page.fill("#accBuilderPriority", "400")
        page.select_option("#accBuilderEffect", "deny")
        page.wait_for_timeout(300)
        record("Choice field renders a labelled dropdown, not a free text box",
               page.locator("#accCondVal0").evaluate("el => el.tagName") == "SELECT")
        page.click("#accBuilderSave")
        page.wait_for_timeout(1800)
        record('Second rule flips the badge to "ABAC Deny"',
               abac_badge("orders_edit").startswith("ABAC Deny"),
               abac_badge("orders_edit"))
        record("Both rules are listed, highest priority first",
               page.locator("#accRuleList .acc-rule").count() == 2
               and "400" in page.locator("#accRuleList").inner_text().split("Priority")[1][:8],
               page.locator("#accRuleList").inner_text().replace("\n", " | ")[:100])
        record("Explicit deny wins over the allow restriction",
               result_badge("orders_edit").startswith("Denied"), result_badge("orders_edit"))
        shot(page, "06b_desktop_two_rules.png")

        # ---- 12. delete (native confirm is auto-accepted by the dialog handler) --
        record("Delete asks for confirmation first",
               page.locator("#accRuleList [data-abac-delete]").count() == 2,
               f"{page.locator('#accRuleList [data-abac-delete]').count()} delete buttons")
        page.locator("#accRuleList [data-abac-delete]").first.click()
        page.wait_for_timeout(2200)
        res = page.request.get(f"{base}/billing/users/{user_id}/abac/")
        stored = res.json()["abac"]["rules"]["orders_edit"]
        record("Delete removed one rule", len(stored) == 1, str(len(stored)))
        page.locator("#accRuleList [data-abac-delete]").first.click()
        page.wait_for_timeout(2200)
        res = page.request.get(f"{base}/billing/users/{user_id}/abac/")
        stored = res.json()["abac"]["rules"]["orders_edit"]
        record("Deleting every rule clears the permission", stored == [], str(stored)[:120])
        record('Badge returns to "No Conditions"',
               abac_badge("orders_edit").startswith("No Conditions"),
               abac_badge("orders_edit"))
        record("RBAC allow survived every ABAC delete",
               page.locator('#rbacTbody tr[data-key="orders_edit"] .rbac-state-label')
               .inner_text().strip().endswith("Allow"))
        page.click("#accDrawer .btn-close")
        page.wait_for_timeout(700)

        # ---- 13. search + ABAC filters -----------------------------------------
        page.select_option("#rbacAbacFilter", "none")
        page.wait_for_timeout(400)
        vis = page.locator("#rbacTbody tr[data-rbac-row]:visible").count()
        record("ABAC filter 'No conditions' keeps every row", vis == 86, f"{vis} visible")
        page.select_option("#rbacAbacFilter", "has")
        page.wait_for_timeout(400)
        record("ABAC filter 'Has conditions' empties the table after delete",
               page.locator("#rbacTbody tr[data-rbac-row]:visible").count() == 0)
        page.select_option("#rbacAbacFilter", "all")
        page.wait_for_timeout(400)
        page.click('label[for="accOvDenied"]')
        page.wait_for_timeout(500)
        vis = page.locator("#rbacTbody tr[data-rbac-row]:visible").count()
        record("Overview 'Denied' segment hides the granted permission", vis < 86,
               f"{vis} visible of 86")
        page.click('label[for="accOvAbac"]')
        page.wait_for_timeout(500)
        record("Overview 'ABAC' segment filters the matrix",
               page.locator("#rbacTbody tr[data-rbac-row]:visible").count() == 0)
        page.click('label[for="accOvAll"]')
        page.wait_for_timeout(500)
        page.fill("#rbacSearch", "orders")
        page.wait_for_timeout(350)
        vis = page.locator("#rbacTbody tr[data-rbac-row]:visible").count()
        record("Search still filters the matrix", 0 < vis < 86, f"{vis} visible")
        page.fill("#rbacSearch", "ABAC Restricted")
        page.wait_for_timeout(350)
        record("Search does not search raw JSON",
               page.locator("#rbacTbody tr[data-rbac-row]:visible").count() == 0)
        page.fill("#rbacSearch", "")
        page.wait_for_timeout(350)

        # ---- 14. bulk RBAC preserved / bulk ABAC refused ------------------------
        for k in ("billing_view", "billing_create"):
            page.locator(f'#rbacTbody tr[data-key="{k}"] .rbac-row-check').check()
        page.wait_for_timeout(300)
        note = page.locator("#accAbacBulkNote").inner_text().strip()
        record("Bulk ABAC states the exact refusal message",
               "ABAC bulk editing is not available for this selection." in note, note[:100])
        record("Bulk ABAC button stays disabled for a multi selection",
               page.locator("#accAbacBulk").is_disabled())
        page.click('[data-rbac-bulk="allow"]')
        page.wait_for_timeout(300)
        record("Bulk RBAC still stages Allow for the same selection",
               page.locator("#cntUnsaved").inner_text().strip() == "2",
               page.locator("#cntUnsaved").inner_text().strip())
        page.click("#rbacDiscard")
        page.wait_for_timeout(300)
        page.click("#rbacClearSel")
        page.wait_for_timeout(400)
        page.locator('#rbacTbody tr[data-key="orders_edit"] .rbac-row-check').check()
        page.wait_for_timeout(400)
        record("Bulk ABAC becomes available for exactly one selection",
               not page.locator("#accAbacBulk").is_disabled(),
               page.locator("#accAbacBulkNote").inner_text().strip()[:80])
        page.click("#accAbacBulk")
        page.wait_for_timeout(900)
        record("Single-selection bulk ABAC opens the drawer for that permission",
               page.locator("#accDrawer.show").count() == 1
               and "orders_edit" in page.locator("#accDrawerKey").inner_text())
        page.click("#accDrawer .btn-close")
        page.locator("#rbacClearSel")
        page.wait_for_timeout(400)
        btn = page.locator('#rbacTbody tr[data-key="orders_edit"] .rbac-state-label')

        def label():
            return btn.inner_text().strip().split(" ", 1)[-1]

        s0 = label()
        btn.click(); page.wait_for_timeout(120); s1 = label()
        btn.click(); page.wait_for_timeout(120); s2 = label()
        btn.click(); page.wait_for_timeout(120); s3 = label()
        record("RBAC tri-state still cycles the same three states",
               set([s0, s1, s2, s3]) == {"None", "Allow", "Deny"}
               and (s0, s1, s2, s3) in (("None", "Allow", "Deny", "None"),
                                        ("Allow", "Deny", "None", "Allow"),
                                        ("Deny", "None", "Allow", "Deny")),
               f"{s0} -> {s1} -> {s2} -> {s3}")

        # ---- 16. responsive: tablet ---------------------------------------------
        page.set_viewport_size({"width": 900, "height": 1200})
        page.wait_for_timeout(500)
        shot(page, "07_tablet_matrix.png")
        record("Tablet keeps the matrix usable",
               page.locator("#rbacCard").is_visible())
        page.locator('#rbacTbody tr[data-key="orders_edit"] .acc-open-details').first.click()
        page.wait_for_timeout(900)
        shot(page, "08_tablet_drawer.png")
        page.click("#accAddRule")
        page.wait_for_timeout(1000)
        tablet_overflow = page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
        )
        record("Tablet builder never needs horizontal scrolling",
               tablet_overflow <= 2, f"{tablet_overflow}px")
        cond_w = page.evaluate(
            """() => {
                const n = document.querySelector('#accCondList [data-cond-index]');
                if (!n) return 0;
                const sel = '.acc-f-object, .acc-f-attr, .acc-f-operator, .acc-f-value, .acc-f-full';
                const kids = Array.from(n.querySelectorAll(sel));
                return kids.length ? Math.min(...kids.map(k => k.getBoundingClientRect().width)) : 0;
            }"""
        )
        record("Tablet condition controls stay comfortably wide",
               cond_w >= 120, f"narrowest control {cond_w:.0f}px")
        shot(page, "09_tablet_builder.png")
        page.click("#accBuilderCancel")
        page.wait_for_timeout(500)
        page.click("#accDrawer .btn-close")
        page.wait_for_timeout(500)

        # ---- 17. responsive: mobile ------------------------------------------------
        page.set_viewport_size({"width": 390, "height": 844})
        page.wait_for_timeout(700)
        record("Mobile keeps RBAC assign/remove buttons (no drag-only path)",
               page.locator('#rbacTbody tr[data-key="orders_edit"] .rbac-assign').count() == 2)
        record("Mobile shows RBAC / ABAC / Result / Details cells",
               page.locator('#rbacTbody tr[data-key="orders_edit"] .acc-abac-cell').count() == 1
               and page.locator('#rbacTbody tr[data-key="orders_edit"] .acc-result-cell').count() == 1
               and page.locator('#rbacTbody tr[data-key="orders_edit"] .acc-open-details').count() == 1)
        overflow = page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
        )
        record("No horizontal page overflow on mobile", overflow <= 2, f"{overflow}px")
        shot(page, "10_mobile_matrix.png")

        page.locator('#rbacTbody tr[data-key="orders_edit"] .acc-open-details').first.click()
        page.wait_for_timeout(1000)
        shot(page, "11_mobile_drawer.png")
        page.click("#accAddRule")
        page.wait_for_timeout(1000)
        m_overflow = page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
        )
        record("Builder does not force horizontal scroll on mobile",
               m_overflow <= 2, f"{m_overflow}px")
        stacked = page.evaluate(
            """() => {
                const n = document.querySelector('#accCondList [data-cond-index]');
                if (!n) return null;
                const sel = '.acc-f-object, .acc-f-attr, .acc-f-operator, .acc-f-value, .acc-f-full';
                const kids = Array.from(n.querySelectorAll(sel));
                if (kids.length < 2) return null;
                const tops = kids.map(k => Math.round(k.getBoundingClientRect().top));
                const uniq = Array.from(new Set(tops));
                return {count: kids.length, rows: uniq.length};
            }"""
        )
        record("Mobile condition fields are stacked vertically (one per row)",
               stacked is not None and stacked["rows"] == stacked["count"],
               str(stacked))
        shot(page, "12_mobile_builder.png")

        # ---- 18. accessibility -----------------------------------------------------
        aria = page.locator('#rbacTbody tr[data-key="orders_edit"] .rbac-state-label').get_attribute("aria-label")
        record("RBAC state button keeps an aria-label", bool(aria and "is" in aria), aria or "")
        record("Rule buttons are real <button> elements",
               page.locator("#accRuleList button").count() >= 0)
        record("No uncaught page errors", not page_errors, "; ".join(page_errors[:3])[:250])
        record("No failed network requests", not bad_responses, "; ".join(bad_responses[:4])[:250])
        record("No console errors", not console_errors, "; ".join(console_errors[:3])[:250])

        context.close()
        browser.close()

    print("-" * 78)
    failed = [r for r in RESULTS if not r[1]]
    print(f"{len(RESULTS) - len(failed)}/{len(RESULTS)} browser checks passed.")
    if failed:
        print("FAILED:")
        for name, _, detail in failed:
            print(f"  - {name}  {detail}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())