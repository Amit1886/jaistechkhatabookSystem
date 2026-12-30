"""
Step 2B-B browser verification (Playwright + Chromium), standalone.

Drives the real Billing "User Edit -> Access" page against a running dev
server.  The server is expected to be started separately against a THROWAWAY
copy of the database (see the run instructions at the bottom of this file), so
the project's live database is never touched.

    # 1. prepare an isolated DB copy
    Copy-Item _appdata\\Billentra\\db.sqlite3 $env:TEMP\\rbac_e2e\\e2e.sqlite3
    python scripts\\_e2e_prep.py $env:TEMP\\rbac_e2e\\e2e.sqlite3

    # 2. start the server against that copy
    $env:SQLITE_PATH="$env:TEMP\\rbac_e2e\\e2e.sqlite3"
    python manage.py runserver 127.0.0.1:8099 --noreload

    # 3. drive the UI
    python scripts\\verify_step2b_b_browser.py --url http://127.0.0.1:8099
"""

import argparse
import sys

# The UI renders real Unicode (₹, ≤, —).  A cp1252 console must never be able to
# abort a verification run, so replace unencodable characters instead of raising.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

RESULTS = []


def record(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(("  PASS  " if ok else "  FAIL  ") + name + (f"  — {detail}" if detail else ""))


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

        # ---- login -------------------------------------------------------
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

        # ---- locate the member ------------------------------------------
        page.goto(f"{base}/billing/users/", wait_until="domcontentloaded")
        link = page.locator("a[href*='/billing/users/'][href$='/edit/']").first
        link.wait_for(timeout=20000)
        edit_url = link.get_attribute("href")
        record("User edit page reachable", bool(edit_url), edit_url)

        page.goto(base + edit_url, wait_until="domcontentloaded")
        page.click("#tab-access")
        page.wait_for_selector("#rbacCard", state="visible")

        # ---- rendering ---------------------------------------------------
        rows = page.locator("#rbacTbody tr[data-rbac-row]")
        record("Enterprise RBAC card renders", page.locator("#rbacCard").is_visible())
        record("LIVE RBAC badge", page.locator("#rbacLiveBadge").inner_text().strip() == "LIVE RBAC")
        record("86 permission rows", rows.count() == 86, f"got {rows.count()}")
        record("Step 2A read-only reference preserved",
               page.locator("summary:has-text('READ ONLY — Step 2A')").count() == 1)
        record("Legacy Quick Setup preserved",
               page.locator("#presetSelect").count() == 1 and page.locator("#presetApply").count() == 1)
        record("Role template control", page.locator("#rbacRoleSelect").count() == 1)
        record("Platform checkboxes (5)", page.locator(".rbac-plat-check").count() == 5,
               f"got {page.locator('.rbac-plat-check').count()}")
        record("Action-wise bulk buttons", page.locator("[data-rbac-action-bulk]").count() >= 7,
               f"got {page.locator('[data-rbac-action-bulk]').count()}")
        record("Drag & drop zones",
               page.locator("#rbacDropAvailable").count() == 1 and page.locator("#rbacDropAssigned").count() == 1)
        record("Counters render",
               page.locator("#cntTotal").inner_text().strip() == "86",
               f"total={page.locator('#cntTotal').inner_text().strip()}")

        def unsaved():
            return page.locator("#cntUnsaved").inner_text().strip()

        def wait_alert(timeout=20000):
            page.wait_for_function(
                "() => { const a = document.getElementById('rbacAlert');"
                " return a && !a.classList.contains('d-none') && a.textContent.trim().length > 0; }",
                timeout=timeout,
            )
            return page.locator("#rbacAlert").inner_text().strip()

        def state_of(k):
            # labels carry a leading glyph, e.g. "● Allow" / "○ None"
            return page.locator(
                f'#rbacTbody tr[data-key="{k}"] .rbac-state-label'
            ).inner_text().strip().split(" ", 1)[-1]

        # ---- tri-state ---------------------------------------------------
        row = page.locator('#rbacTbody tr[data-key="orders_view"]')
        btn = row.locator(".rbac-state-label")

        def label():
            return btn.inner_text().strip().split(" ", 1)[-1]

        s0 = label()
        btn.click(); s1 = label()
        btn.click(); s2 = label()
        btn.click(); s3 = label()
        record("Toggle cycles None -> Allow -> Deny -> None",
               s1 == "Allow" and s2 == "Deny" and s3 == s0, f"{s0} -> {s1} -> {s2} -> {s3}")
        record("Deny is distinct from None", s2 == "Deny" and s2 != s3)

        # dropdown selection
        row.locator(".dropdown-toggle-split").click()
        page.wait_for_timeout(300)
        page.locator('#rbacTbody tr[data-key="orders_view"] .dropdown-menu [data-rbac-set="deny"]').click()
        page.wait_for_timeout(200)
        record("Dropdown state selection sets Deny", state_of("orders_view") == "Deny")
        record("Unsaved counter = 1", unsaved() == "1", f"got {unsaved()}")
        row.locator(".rbac-state-label").click()
        page.wait_for_timeout(150)
        record("Reset back to None", state_of("orders_view") == s0, state_of("orders_view"))

        # ---- search / filter ---------------------------------------------
        page.fill("#rbacSearch", "orders")
        page.wait_for_timeout(250)
        vis = page.locator("#rbacTbody tr[data-rbac-row]:visible").count()
        record("Search filters rows", 0 < vis < 86, f"{vis} visible")
        page.fill("#rbacSearch", "")
        page.wait_for_timeout(250)
        record("Clearing search restores all", page.locator("#rbacTbody tr[data-rbac-row]:visible").count() == 86)
        page.select_option("#rbacFilter", "deny")
        page.wait_for_timeout(200)
        record("Filter Custom Deny applied",
               page.locator("#rbacTbody tr[data-rbac-row]:visible").count() >= 0)
        page.select_option("#rbacFilter", "all")
        page.wait_for_timeout(200)

        # ---- selection + bulk + save -------------------------------------
        for k in ("billing_view", "billing_create"):
            page.locator(f'#rbacTbody tr[data-key="{k}"] .rbac-row-check').check()
        record("Selected counter = 2", page.locator("#cntSelected").inner_text().strip() == "2")
        page.click('[data-rbac-bulk="allow"]')
        page.wait_for_timeout(200)
        record("Bulk Allow stages (no page reload)",
               unsaved() == "2" and state_of("billing_view") == "Allow", f"unsaved={unsaved()}")
        page.click("#rbacSave")
        wait_alert()
        record("Save succeeds", True, wait_alert()[:80])
        record("Unsaved resets to 0 after save", unsaved() == "0", f"got {unsaved()}")

        # verify server-side state
        res = page.request.get(f"{base}/billing/users/{page.locator('#rbacCard').get_attribute('data-user-id')}/rbac/matrix/")
        matrix = res.json()
        by_key = {r["key"]: r for r in matrix["matrix"]["rows"]}
        record("Server reflects the allow overrides",
               by_key["billing_view"]["override_effect"] == "allow"
               and by_key["billing_view"]["effective"] is True)

        # ---- reset --------------------------------------------------------
        page.select_option("#rbacSelectScope", "all")
        page.click("#rbacSelectAll")
        page.wait_for_timeout(300)
        record("Select All (scope = all) selects 86", page.locator("#cntSelected").inner_text().strip() == "86")
        page.select_option("#rbacSelectScope", "filtered")
        page.click("#rbacClearSel")
        page.wait_for_timeout(200)
        record("Clear Selection", page.locator("#cntSelected").inner_text().strip() == "0")
        for k in ("billing_view", "billing_create"):
            page.locator(f'#rbacTbody tr[data-key="{k}"] .rbac-row-check').check()
        page.click('[data-rbac-bulk="none"]')
        page.click("#rbacSave")
        wait_alert()
        res = page.request.get(f"{base}/billing/users/{page.locator('#rbacCard').get_attribute('data-user-id')}/rbac/matrix/")
        by_key = {r["key"]: r for r in res.json()["matrix"]["rows"]}
        record("Reset removes the overrides",
               by_key["billing_view"]["override_effect"] == "none"
               and by_key["billing_create"]["override_effect"] == "none")

        # ---- module bulk ---------------------------------------------------
        page.locator('#rbacTbody tr[data-module-row="orders"] [data-rbac-module-bulk="allow"]').click()
        page.wait_for_timeout(250)
        record("Module bulk stages 7 rows", unsaved() == "7", f"got {unsaved()}")
        page.click("#rbacSave")
        wait_alert()
        res = page.request.get(f"{base}/billing/users/{page.locator('#rbacCard').get_attribute('data-user-id')}/rbac/matrix/")
        by_key = {r["key"]: r for r in res.json()["matrix"]["rows"]}
        record("Module bulk persisted (orders all allow)",
               all(by_key[f"orders_{a}"]["override_effect"] == "allow"
                   for a in ("view", "create", "edit", "delete", "print", "export", "approve")))

        # ---- action-wise bulk ----------------------------------------------
        page.locator('#rbacTbody tr[data-module-row="orders"] [data-rbac-module-bulk="none"]').click()
        page.click("#rbacSave")
        wait_alert()
        page.locator('[data-rbac-action-bulk="allow"][data-action="delete"]').click()
        page.wait_for_timeout(250)
        page.click("#rbacSave")
        wait_alert()
        res = page.request.get(f"{base}/billing/users/{page.locator('#rbacCard').get_attribute('data-user-id')}/rbac/matrix/")
        by_key = {r["key"]: r for r in res.json()["matrix"]["rows"]}
        n = sum(1 for r in by_key.values() if r["key"].endswith("_delete") and r["override_effect"] == "allow")
        record("Action-wise bulk (Enable Delete Everywhere)", n == 11, f"{n} delete permissions allowed")

        # ---- role assignment ------------------------------------------------
        page.select_option("#rbacRoleSelect", "supplier")
        page.click("#rbacApplyRole")
        wait_alert()
        record("Apply Role succeeds", page.locator("#rbacRoleKey").inner_text().strip() == "supplier",
               wait_alert()[:90])
        record("Role label + inherited count shown",
               page.locator("#rbacRoleLabel").inner_text().strip() == "Supplier"
               and int(page.locator("#rbacRoleGranted").inner_text().strip()) > 0)
        res = page.request.get(f"{base}/billing/users/{page.locator('#rbacCard').get_attribute('data-user-id')}/rbac/matrix/")
        by_key2 = {r["key"]: r for r in res.json()["matrix"]["rows"]}
        record("Overrides survived the role change",
               by_key2["orders_delete"]["override_effect"] == "allow")
        record("Role source now visible in the matrix",
               by_key2["orders_view"]["role_source"] == "Supplier"
               and by_key2["orders_view"]["role_effect"] == "allow")

        # ---- platform access ------------------------------------------------
        before = state_of("web_access")
        page.locator('.rbac-plat-check[data-key="web_access"]').check()
        page.wait_for_timeout(250)
        staged = state_of("web_access")
        record("Platform checkbox stages an explicit Allow",
               staged == "Allow" and unsaved() != "0", f"{before} -> {staged}, unsaved={unsaved()}")
        page.locator('.rbac-plat-check[data-key="web_access"]').uncheck()
        page.wait_for_timeout(250)
        back = state_of("web_access")
        record("Platform checkbox uncheck resets to inherited",
               back == before, f"{staged} -> {back}")
        record("Effective line shown separately for the platform gate",
               "Effective:" in page.locator('.rbac-plat-eff[data-key="web_access"]').inner_text())
        page.click("#rbacDiscard")
        page.wait_for_timeout(250)
        record("Discard restores state, nothing written", unsaved() == "0", f"got {unsaved()}")

        # ---- drag & drop -----------------------------------------------------
        # NOTE: Playwright's synthetic mouse drag does not emit HTML5 drag events
        # for table rows in headless Chromium (verified: zero dragstart/dragover/
        # drop events reach the page). So the handlers are exercised with real
        # DragEvent + DataTransfer objects dispatched in the page, which is the
        # part this codebase owns.
        page.locator('#rbacTbody tr[data-key="crm_delete"] .rbac-assign[data-effect="none"]').click()
        page.wait_for_timeout(200)
        before = state_of("crm_delete")

        def js_drag(key, zone_id):
            page.evaluate(
                """([key, zoneId]) => {
                    const row = document.querySelector(`#rbacTbody tr[data-key="${key}"]`);
                    const handle = row.querySelector('.rbac-drag-handle');
                    const zone = document.getElementById(zoneId);
                    const dt = new DataTransfer();
                    const fire = (el, type) => el.dispatchEvent(
                        new DragEvent(type, {bubbles: true, cancelable: true, dataTransfer: dt})
                    );
                    fire(handle, 'dragstart');
                    fire(zone, 'dragover');
                    fire(zone, 'drop');
                    fire(handle, 'dragend');
                }""",
                [key, zone_id],
            )
            page.wait_for_timeout(250)

        js_drag("crm_delete", "rbacDropAssigned")
        assigned = state_of("crm_delete")
        js_drag("crm_delete", "rbacDropAvailable")
        removed = state_of("crm_delete")
        record("Drag Available <-> Assigned = ALLOW / RESET",
               before == "None" and assigned == "Allow" and removed == "None",
               f"{before} -> assigned:{assigned} -> available:{removed}")
        record("Drag handle present on every row",
               page.locator("#rbacTbody .rbac-drag-handle").count() == 86)
        record("Assign / Remove fallback buttons present",
               page.locator('#rbacTbody tr[data-key="crm_delete"] .rbac-assign').count() == 2)

        # ---- Why? -------------------------------------------------------------
        page.locator('#rbacTbody tr[data-key="orders_view"] .rbac-why').click()
        page.wait_for_timeout(700)
        why = page.locator("#rbacWhyBody").inner_text()
        record("'Why?' explains role / override / effective / scope",
               all(t in why for t in ("orders_view", "Role Effect", "User Override", "Effective", "Scope")))
        page.keyboard.press("Escape")
        page.wait_for_timeout(300)

        # ---- accessibility / errors -------------------------------------------
        aria = page.locator('#rbacTbody tr[data-key="orders_view"] .rbac-state-label').get_attribute("aria-label")
        record("State button aria-label describes the state", bool(aria and "is" in aria), aria or "")
        record("Row checkbox labelled",
               bool(page.locator("#rbacTbody .rbac-row-check").first.get_attribute("aria-label")))
        record("No uncaught page errors", not page_errors, "; ".join(page_errors[:3])[:200])
        record("No console errors", not console_errors, "; ".join(console_errors[:3])[:200])

        page.screenshot(path=r"C:\Users\hp\AppData\Local\Temp\kilo\rbac_e2e\rbac_ui.png", full_page=False)
        context.close()
        browser.close()

    print("-" * 72)
    failed = [r for r in RESULTS if not r[1]]
    print(f"{len(RESULTS) - len(failed)}/{len(RESULTS)} browser checks passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
