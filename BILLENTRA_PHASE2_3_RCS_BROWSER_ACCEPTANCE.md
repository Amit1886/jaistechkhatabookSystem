# Billentra Phase 2.3 — RCS Browser Acceptance

Date: 2026-11-30 (Asia/Kolkata)  
Status: **CONDITIONAL**

## Environment evidence

- Requested route: `http://127.0.0.1:8080/messaging/rcs/`
- Port 8080 had no listener when inspected.
- Playwright command is installed, but no authorised authenticated browser session was available.
- The active desktop database intentionally still has pending RCS migration(s). Normal server start was not used because applying migrations was explicitly prohibited; without them, the route correctly renders its migration-unavailable state rather than tenant records.

## Actual browser evidence

No authenticated browser session was run. Therefore sidebar click-through, brand draft creation, consent persistence, composer draft, inbox modal, responsive dimensions, keyboard flow, console and network evidence are **NOT RUN** and are not claimed as passed.

## Code-level evidence

- Authenticated Django Client test passed for `/messaging/rcs/` with HTTP 200 and the `RCS Business Messaging` / `Live delivery disabled` safety content.
- RCS suite: 5 tests in 6.010 seconds — `OK` on the isolated DB.
- The Financial Hub links to the RCS Hub by `{% url 'rcs_messaging:hub' %}`.

## Manual browser acceptance once an approved dev DB is migrated

1. Use an authorised tenant-owner session and open `/billing/wallet/`, then select **RCS Hub**.
2. Verify `/messaging/rcs/` is authenticated; test an unrelated tenant user receives no other tenant’s brands/messages/consents.
3. Create a sandbox brand draft, record consent using synthetic data, validate a rich draft and open an inbox detail modal.
4. Test 1440px, 768px and 390px plus Tab/Enter/Escape navigation.
5. Inspect console/network; do not use a provider credential or send a message.
