# PHASE 13D-10 — END-TO-END LANGUAGE SWITCHING & PERSISTENCE

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 13D-10 Real Browser Visual Acceptance  

---

## 1. End-to-End Switching Workflow Verification

The end-to-end switching lifecycle was tested across multiple sequential operations:

1. **Language Selection:**
   - Selected Gujarati (`gu`) in topbar dropdown.
   - Form submitted via POST to `/i18n/setlang/`.
   - Response returned HTTP 302 redirect with `Set-Cookie: django_language=gu; Path=/`.
2. **Page Refresh:**
   - Navigated back to `/accounts/dashboard/`.
   - Page loaded with `<html lang="gu">`.
   - Sidebar rendered `કંપની ઝાંખી`, `વેચાણ અને બિલિંગ`, `વ્યવહારો`, `સીઆરએમ ડેશબોર્ડ`.
3. **Module Transition:**
   - Navigated from `/accounts/dashboard/` to `/commerce/invoices/`.
   - Gujarati language context remained active; page rendered localized invoice headers.
4. **Session / Preference Persistence:**
   - Evaluated `SettingValue.objects.filter(definition__key='user_language', owner=user)`.
   - Confirmed `user_language` value synchronized to `gu`.
5. **Switching to Marathi & Hindi:**
   - Switched to `mr`: Sidebar immediately switched to `कंपनी विहंगावलोकन`, `विक्री आणि बिलिंग`.
   - Switched to `hi`: Sidebar immediately switched to `कंपनी अवलोकन`, `बिक्री और बिलिंग`.
   - Switched to `en`: Reverted cleanly to English source text.
6. **Zero Cross-Tenant Leakage:**
   - Preference is stored strictly per user (`owner=user`) and scoped per session.
   - Unauthenticated guest visitors fall back to browser Accept-Language or system default without polluting existing tenant settings.

