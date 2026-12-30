# PHASE 13D-15 — BATCH 3: PRIORITY B POS & CUSTOMER LOCALIZATION REPORT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** Phase 13D-15 — Batch 3  
**Modules:** POS Touch Billing, Kiosk Self-Checkout, Portal Customer Management  
**Date:** November 12, 2026  

---

## 1. Overview

Priority B focused on real-time transaction points: counter POS touch billing, kiosk self-checkout, and customer portal administration. All user interactions, action shortcuts, cart summaries, and customer search interfaces were localized while keeping underlying payment processing, cash settlement, and cart pricing invariants intact.

---

## 2. Remediated Templates

### 1. `pos_billing` (`templates/pos/terminal.html`)
- Added `{% load i18n %}`.
- Localized header: "Universal POS", "Touch Billing Counter", "User", "Last login", "Ready".
- Localized price mode options: "Retail", "Wholesale", "B2B".
- Localized header action chips: "Kiosk", "Hardware", "Voice", "Design".
- Localized barcode scanning input & actions: "Scan barcode, QR, SKU or product name (Auto-Add ON)", "Search / Add", "Toggle Auto-Add Mode", "Auto-Add ON".
- Localized function key shortcuts: "F1 Add", "F2 Qty", "F3 Discount", "F4 Customer", "F5 Hold", "F6 Retrieve", "F7 Pay", "F8 Print", "Esc Clear".
- Localized bill panel & cart: "Current Bill", "Walk-in Customer", "Change", "Items", "Subtotal", "Discount", "GST", "Total".
- Localized payment options: "Cash", "Store UPI", "Gateway", "Active", "Setup", "Split".
- Localized cart actions: "Sync", "Hold", "Checkout", "Print".
- Localized hardware & peripheral status strip: "Held Bills", "Barcode", "QR", "Thermal Print", "Offline Queue", "Touch", "PWA Ready".
- Localized modal titles & buttons: "POS", "Close".

### 2. `self_checkout` (`selfcheckout/templates/selfcheckout/kiosk.html`)
- Audited standalone bilingual/multilingual client dictionary (`dictionary.en`, `dictionary.hi`) and server-side templates.
- Enriched client translation dictionary covering:
  - `offerBanner`: "Offer unlocked" / "ऑफर अनलॉक हुआ"
  - `barcode`: "Barcode" / "बारकोड"
  - `qty`: "Qty" / "मात्रा"
  - `price`: "Price" / "कीमत"
  - `stock`: "Stock" / "स्टॉक"
  - `discount`: "Discount" / "छूट"
  - `subtotal`: "Subtotal" / "सबटोटल"
  - `together`: "Frequently Bought Together" / "अक्सर साथ खरीदा जाता है"
  - `continue`: "Continue" / "जारी रखें"
  - `paymentStatus`: "Waiting for payment scan" / "पेमेंट स्कैन का इंतजार"
  - `processing`: "Processing..." / "प्रोसेसिंग..."
  - `paidConfirm`: "I have paid" / "पेमेंट हो गया"
  - `payNow`: "Open QR payment wall" / "QR पेमेंट खोलें"
  - `idleTitle`: "Are you still there?" / "क्या आप अभी भी हैं?"
  - `idleBody`: "Your cart is saved. Kiosk will reset soon for privacy." / "आपका कार्ट सेव है. प्राइवेसी के लिए कियोस्क जल्द रीसेट होगा."
  - `resume`: "Resume checkout" / "चेकआउट जारी रखें"
  - `scanNext`: "Please scan next item" / "कृपया अगला प्रोडक्ट स्कैन करें"
  - `helpSent`: "Staff has been notified" / "स्टाफ को सूचना भेज दी गई है"
- Added `{% load i18n %}` and wrapped server-side heading titles.

### 3. `portal_manage_customers` (`portal/templates/portal/manage_list.html`)
- Added `{% load i18n %}`.
- Localized title & description: `page_title`, "Create/disable/reset portal access for your parties".
- Localized top action links: "Open Parties", "Settings".
- Localized settings warnings & notices:
  - "Portal is disabled in Settings. Customers/Suppliers will not be able to login until it is enabled."
  - "Portal is disabled in Settings for this role. Logins are currently blocked."
- Localized search bar: "Search", "Search party name", "Reset".
- Localized table headers: "Party", "Mobile", "Portal", "Username", "Action".
- Localized status badges: "Owner", "Unassigned", "Enabled", "Disabled", "Not created", "Manage Portal Access".
- Localized empty state: "No parties found."

---

## 3. Financial & Security Invariance

- Payment methods (Cash, UPI, Split, Payment Gateway) continue to execute through standard transaction routines without modifications to currency amounts.
- Role-based portal access rules and user permission checks are fully preserved.

