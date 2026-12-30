# BILLENTRA — GLOBAL CLICKABLE RECORDS, HISTORY & IN-PAGE DETAIL POPUP UX & ARCHITECTURE SPECIFICATION

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**HEAD Commit:** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`  
**Scope:** Global ERP UX & Step 11 Architecture (Applies ERP-wide across Commerce, Procurement, Inventory, Khata, Ledger, Banking, and Portal)  
**Mode:** STRICT READ-ONLY SPECIFICATION (Design & Implementation Guide Only — Zero Code Modified)  

---

## 1. Existing Reusable Architecture (Verified in Codebase)

Before adding any modal library, polling script, or drawer markup, inspect and reuse what Billentra already ships globally via `templates/base.html` -> `templates/core/pc_universal.html` -> `templates/core/base_ui.html`:

| Layer | Existing File & Symbol | Verified Current Capability | Current Limitations vs Global Requirement |
|---|---|---|---|
| **Global Base Shell** | `templates/core/base_ui.html` (`lines 12–48, 137–166, 646–663`) | Loads Bootstrap 5.3.3 bundle, Bootstrap Icons, Tailwind 2.2.19, jQuery 3.7.1, Select2 4.1.0 sitewide. **Does NOT load HTMX** (uses native `fetch()`). Renders a single `#universalSourceDrawer` (`offcanvas-end`) and toast engine (`kpToast`). | Only provides a right-side financial drawer; zero left history drawer, zero center detail modal container, zero hover/touch preview popover. |
| **Global Clickable Controller** | `static/js/universal_clickable_content.js` (`lines 1–285`, `window.BillentraClickable`) | Intercepts `.clickable-source-btn` / `.clickable-direction-cell` to open `#universalSourceDrawer` via `fetch('/api/transactions/<type>/<id>/source-explanation/')`. | `[data-href]` / `.clickable-entity-link` triggers `window.location.href = href` (full-page reload **losing filters, search, scroll, pagination, tabs, and unsaved form inputs!**). Single drawer only; no Back stack; accounting-heavy English labels. |
| **Template Tag Helpers** | `core/templatetags/universal_clickable_tags.py` (`clickable_badge`, `clickable_direction`, `clickable_date`) | Renders uniform accessible pill buttons/badges with `data-ref-type` and `data-ref-id`. | Defaults to right drawer or full-page 360 redirect; lacks `data-inspect-mode` (`hover`, `history`, `detail`) and human-readable doc-code separation. |
| **Source Trace API** | `core/services/clickable_service.py` (`transaction_source_explanation_api`) & `core/views_identity.py` (`document_relationship_api`) | Returns structured provenance JSON for 10 financial entities via `Transaction360Service` and parent/child doc links via `CentralIdentityService.get_document_source_relationships`. | Uses `owner=user` / `owner=request.user` directly rather than canonical tenant root `_get_owner(request)`. Missing APGS + ABAC checks on endpoints. |
| **Universal Resolver** | `core/services/transaction_360.py` (`Transaction360Service`, 1743 lines) | Resolves bank_transaction, ledger_transaction, invoice, payment, expense, khata_transaction, wallet_transaction, order, stock_ledger, party. | Missing 14 core entities: `purchase_invoice`, `grn`, `batch`, `warehouse`, `requisition`, `rfq`, `quotation`, `approval`, `three_way_match`, `return_note`, `supplier_payment`, `supplier_advance`, `ledger_account`, `ledger_entry`, `product`. |
| **Omni-Search (`Ctrl+K`)** | `static/js/omni_search_modal.js` + `core/services/omni_search_service.py` + `core/views_omni_search.py` | Existing `fetch` + `AbortController` + debounce (`200ms`) + accessible keyboard navigation modal pattern. | Useful visual/fetch pattern to mirror; search results should also trigger Left History / Center Modal without always leaving page. |
| **Confirmation Modal** | `static/js/confirm_modal.js` (`#kpConfirmModal`) | Global Bootstrap 5 confirmation dialog preventing native `window.confirm()` on forms. | Extend `data-confirm` usage to replace remaining `confirm(...)` popups in `procurement/` templates. |
| **Real-Time Transport** | `static/js/universal_realtime_erp.js` (`ws/erp/live/` + cursor polling fallback) | Maintains single tenant-scoped WebSocket / fallback sync across the app. | Reuse its live events to invalidate client-side preview/history cache entries—**do NOT add another global polling timer**. |
| **Audit & Permissions** | `enterprise_control/models.py:AuditLog`, `accounts/roles.py`, `saas/utils/apgs.py`, `enterprise_control/abac_service.py`, `static/js/universal_permission_runtime.js` | Provides structured audit logging, hierarchical APGS permission nodes, ABAC attribute evaluator, and frontend `window.__BILLENTRA_PERMISSION_CONTEXT__`. | Must be enforced cleanly in every new/extended preview, history, and detail JSON endpoint. |

---

## 2. Missing Components Required for the Global UX Contract

1. **Global Compact Preview Card (`QuickHoverCard` / Tap Sheet):** Fast, debounced (`250ms`) hover popover (and tap preview button/sheet on touch devices) displaying 4–6 key facts without loading full ledgers.
2. **Global Left-Side History & Context Panel (`#billentraHistoryDrawer`, `offcanvas-start`):** Dedicated left sliding context drawer showing an entity's connected timeline, balances, stock/orders/bills/payments, exceptions, and plain Hindi/Hinglish explanations.
3. **Global Center Record Detail Modal (`#billentraDetailModal`, `.modal-xl`):** Focused center modal displaying full human-readable document details, line items, quantities/rates/GST, approvals, audit logs, authorized action buttons, and **internal Back/Forward navigation stack** (`< Back to PO`) while keeping the left history panel intact.
4. **Unified Dual-Panel & Navigation Coordinator (`static/js/billentra_quick_inspect.js`):** Extends `window.BillentraClickable` (no second framework) to coordinate Left Panel + Center Modal layout offsets, `history.pushState` (optional safe hash/state without reload), client LRU cache, and focus restoration.
5. **Tenant-Safe Entity Inspection Endpoints (`/api/inspect/...`) + Extended `Transaction360Service` Resolvers:** Covering all 24 ERP entity/document types under unified `_get_owner(request)` + RBAC + APGS + ABAC + Portal authorization.

---

## 3. Global Component Architecture & Interaction Model

### A. Single Semantic HTML Attribute Contract (Replaces Full-Page `window.location.href` Jumps)

Extend `universal_clickable_tags.py` and templates using additive attributes (preserving existing hrefs as progressive-enhancement fallback when opened in new tab via `Ctrl+Click` / middle-click):

```html
<a href="/procurement/orders/481/"
   class="billentra-ref-link"
   data-entity-type="purchase_order"
   data-entity-id="481"
   data-display-code="ORD-2026-0041"
   data-default-action="detail"   <!-- 'detail' (center modal) | 'history' (left panel) -->
   data-preview="true">
   ORD-2026-0041
</a>
```

- **Middle-click / `Ctrl+Click` / `Shift+Click`:** Preserves browser default behavior (opens full detail page in new tab).
- **Hover (Pointer device `hover: hover`):** Shows compact **Quick Preview Card** after `250ms` hover intent delay (`150ms` close grace so user can move cursor onto card).
- **Touch / Mobile (`hover: none` or `< 768px`):** Long-press or dedicated subtle `👁` quick-peek button opens **Tap Preview Sheet**; single tap opens Left Panel (`history`) or Center Modal (`detail`) cleanly without hover dependency.
- **Click (`data-default-action="history"` — Parties, Products, Warehouses, Ledger Accounts, Businesses):** Opens **Left History Panel (`#billentraHistoryDrawer`)**.
- **Click (`data-default-action="detail"` — Documents, POs, GRNs, Bills, Payments, Batches, Vouchers, Entries, Approvals, Exceptions):** Opens **Center Detail Modal (`#billentraDetailModal`)** — and offers `"Sidebar mein poori history dekhein"` button to open parent Supplier/Product/Account in the Left Panel if not already open.

### B. Coordinated Dual-Panel Workflow (Zero Occlusion, Same-Page State Preserved)

Required interaction chain on **any** page (e.g., Supplier Invoice page with active filters/search/unsaved draft):

1. User clicks **Supplier Name** (`Sharma Traders`) -> **Left History Panel** (`420px`, `offcanvas-start`) slides open on the left; **underlying page scroll, search text, filters, tab, and form values remain untouched**.
2. User clicks **`ORD-2026-0041`** inside the Left History Panel -> **Center Detail Modal** (`#billentraDetailModal`, shifted smoothly right of the left drawer on `>=1200px` desktop: `left: 432px; right: 16px;`) opens PO details. **Left History Panel remains open and interactive.**
3. Inside the PO Center Detail Modal, user clicks **`GRN-2026-0042`** -> Center Modal pushes `purchase_order:481` onto its in-modal navigation stack (`modalStack`) and loads `grn:42` in-place, showing **`← Wapas PO (ORD-2026-0041)`** at the top left of the modal header!
4. User clicks **Supplier Batch `B-09`** inside GRN -> pushes `grn:42` onto `modalStack` -> inspects Batch expiry/rack/stock movements.
5. Clicking **Back (`←`)** pops back cleanly (`Batch -> GRN -> PO`); clicking **Close (`×` or `Esc`)** closes the top active layer first (`Modal` before `Left Drawer`), returning focus smoothly to the element that triggered it on the original Supplier Invoice page — **with 0 reloads and 0 lost state**.

### C. Z-Index & Backdrop Coordination Matrix

| Layer | Z-Index | Backdrop Rule | Expand / Navigation Controls |
|---|---|---|---|
| **Base Page** | `1`–`1030` | Never mutated on inspect open | Original URL, filters, search, pagination, tabs, form fields intact |
| **Left History Panel (`#billentraHistoryDrawer`)** | `1050` | Light/non-blocking backdrop (`data-bs-backdrop="false"` on desktop `>=1200px` so both panels are co-visible; dim backdrop `<1200px`) | Close (`×`), Pop-out Full Page (`↗`), Pin/Refresh (`↻`), Switch Entity Filter |
| **Center Detail Modal (`#billentraDetailModal`)** | `1065` | Translucent modal backdrop (`1060`) avoiding obscuring Left Drawer on `>=1200px` | **Back Stack (`←`)**, **Expand Full-Width / Half-Split (`⤢`)**, **Open Left History (`◧`)**, Open Full Page (`↗`), Close (`×`) |
| **Action Confirm Modal (`#kpConfirmModal`)** | `1080` | Standard blocking backdrop (`1075`) | Appears cleanly **above** Detail Modal when approving/confirming |
| **Hover Quick Preview Popover** | `1090` | No backdrop (auto-hides on mouseleave/scroll/`Esc`/open panel) | `"Poori History"`, `"Details"`, Close on `Esc` |

---

## 4. Complete Entity-to-Preview / History / Detail Mapping (All 24 Entities)

> **Human-Readable Rule:** Every preview, panel, and modal displays the **business document number/name** (`ORD-2026-0041`, `GRN-2026-0042`, `SH-884`, `Sharma Traders`) as the headline. Raw database PKs (`id=481`) appear **only** inside a collapsed `"Advanced / Technical Info"` drawer at the bottom for authorized admins.

| # | Entity Key | Headline Identity (Non-PK) | Hover / Tap Preview Fields (Max 6) | Left History Panel Contents *(Connected Timeline)* | Center Detail Modal Contents + Authorized Actions |
|---|---|---|---|---|---|
| **1** | `supplier` (`khataapp.Party`) | Name + Supplier Code / GSTIN | Name, Mobile, City/Address, Total Purchases, Outstanding Payable, Hold/Active status | Profile & Tenant owner, GST/Payment Terms, All POs, GRNs, Supplier Bills, Payments, Advances, Debit Notes/Returns, Mismatch Holds, Audit log | *(Usually opens Left Panel; if opened in Center: full Khata statement summary + Edit/Record Payment CTAs)* |
| **2** | `customer` (`khataapp.Party`) | Name + Customer Code / Mobile | Name, Mobile, Address, Credit Limit/Grade, Total Sales, Receivable Balance | Profile & Tenant owner, Sales Orders, Sales Invoices, Receipts, Credit Notes, Khata ledger timeline, Reminders/Audit log | Quick customer ledger statement & due breakdown + Record Receipt CTA |
| **3** | `product` (`commerce.Product`) | Product Name + SKU / HSN | Name, SKU, Current Stock across godowns, Selling/Purchase Price, Reorder status | Product specs, Approved Suppliers & last rates, PO history, GRN arrivals, Active Batches & Expiry, Warehouse stocks, Sales history, Stock Ledger movements, Returns | Full Product card + Stock by Godown/Batch table + Recent Supplier Bills |
| **4** | `purchase_order` (`commerce.Order:PURCHASE`) | `order.invoice_number` (`ORD-...`) | PO No, Supplier Name, Order Date, Ordered Qty, Total ₹, Delivery/Ack status | **Opens parent Supplier History on left** (if triggered) or PO Lifecycle Timeline (PR -> PO -> Approvals -> Supplier Ack -> GRNs -> Bills -> Payments) | Supplier, Warehouse, Ordered Items (Qty/Rate/GST/Discount), Approval & SoD actors, Linked GRNs/Bills, Print PDF / Create GRN / Enter Bill |
| **5** | `sales_order` (`commerce.Order:SALE`) | `order.invoice_number` (`SO-...` / `ORD-...`) | Order No, Customer Name, Order Date, Total Qty, Total ₹, Fulfillment status | Customer History on left or Sales Lifecycle Timeline (Quote -> Order -> Invoice -> Payment) | Customer, Warehouse, Items, Tax/Discounts, Invoice & Payment links, Created/Assigned by, Print PDF |
| **6** | `purchase_requisition` (`PurchaseRequisition`) | `pr.requisition_number` | PR No, Department/Creator, Request Date, Total Items, Est. Value, Approval status | Requisition workflow (Request -> Approval steps -> Quotations -> Converted POs) | Requested items, Justification notes, Approval step chain, Converted PO links |
| **7** | `grn` (`GoodsReceiptNote`) | `grn.grn_number` | GRN No, Supplier Name, Godown Name, Received vs Accepted Qty, QC/Stock status | PO + Warehouse intake timeline (Delivery Challan -> QA Check -> Stock Posted -> Linked Supplier Bill status) | PO ref (`ORD-...`), Transporter/Challan, Warehouse, Line-by-line Ordered/Received/Accepted/Rejected/Damaged, Batches created, Stock Ledger link, *"Enter/Match Bill"* CTA |
| **8** | `purchase_invoice` (`PurchaseInvoice`) | `inv.invoice_number` *(Supplier Bill No)* | Bill No, Supplier Name, Bill Total ₹, Paid ₹, Remaining ₹, Match Traffic-Light (`🟢/🔴`) | Parent Supplier / PO / GRN timeline on left | Business, Supplier, PO (`ORD-...`), GRNs (`GRN-...`), Warehouse/Batch, Items (Ordered vs Received vs Billed + GST% diff), Bill Photo/PDF preview, Paid/Payable, Next Step (`Confirm` / `Debit Note` / `Pay`) |
| **9** | `sales_invoice` (`commerce.Invoice`) | `inv.number` | Invoice No, Customer Name, Bill Total ₹, Paid ₹, Balance Due ₹, Payment status | Customer / Order / Receipts / Credit Notes timeline | Line items, GST breakup, Receipts, Linked Ledger Voucher, Download PDF / Record Receipt |
| **10** | `batch` (`ProductBatch`) | `batch.batch_number` | Batch No, Product Name, Warehouse, Available Qty, Mfg/Expiry date, Status | Trace from Supplier -> PO -> GRN -> Stock In -> Stock Out/Sales/Transfers | Batch quantity breakdown, Expiry alert, Unit landed cost, Movement history inside this batch |
| **11** | `warehouse` (`Warehouse`) | Warehouse Name + Code | Name, Location/Branch, Total SKUs, Low Stock Alerts, Stock Value | Warehouse GRN receipts, Transfers IN/OUT, Critical reorder items, Dispatch log | Stock inventory table (filtered to warehouse) + Recent GRNs & Transfers |
| **12** | `stock_movement` (`StockLedger`) | Ref Doc (`GRN-...` / `INV-...`) | Date, Product, Warehouse, `+IN / -OUT Qty`, Running Stock, Source Document | Product's recent warehouse movements & linked batch | Full stock movement provenance: Triggering GRN/Invoice/Return/Transfer, Qty, Before -> After balance, Posted by |
| **13** | `payment` (`SupplierPayment` / `commerce.Payment`) | Receipt/Payment/UTR Ref | Party Name, Amount ₹, Mode (UPI/Bank/Cash/Cheque), Clearing Status, Allocated Bills | Party payment history + bank clearing events + advance adjustments | Mode, Bank Account, Cheque/UTR details, Linked Supplier Bills/Orders, GL Voucher link, Created/Approved by, Cheque bounce status |
| **14** | `supplier_advance` (`SupplierPayment(is_advance=True)`) | Payment Ref / Receipt No | Supplier Name, Original Advance ₹, Used ₹, Available Balance ₹, Mode | Timeline of original advance payment + every `SupplierAdvanceAdjustment` & `Refund` | Advance breakdown, Remaining unadjusted amount, Linked bills adjusted against, *"Adjust Against Bill"* CTA |
| **15** | `ledger_account` (`LedgerAccount`) | Code + Account Name | Account Code, Group/Type (Asset/Liability/Expense/Income), Current Balance (Dr/Cr) | Ledger Account running statement (recent Dr/Cr postings) | Account summary, Opening + Period Dr/Cr + Closing balance, Bank link (if bank GL), Drilldown into Vouchers |
| **16** | `ledger_transaction` (`LedgerTransaction`) | `reference_no` or Voucher Code | Voucher Type, Ref No, Date, Source Doc, Total Debit/Credit ₹, Status | Origin Source Document (Bill/Payment/Return) -> GL Lines -> Reconciliation | Plain language `"Khata Impact"` summary + Double-entry Debit/Credit table + Created by + Period Status + Source Document link |
| **17** | `ledger_entry` (`LedgerEntry`) | Parent Voucher `reference_no` + Line Account | Account Name, Debit or Credit ₹, Date, Party/Source, Narration | Parent `LedgerTransaction` + Account timeline | Full parent voucher context highlighting clicked line + balanced counterpart lines + Source doc trace |
| **18** | `return_note` (`ledger.ReturnNote` / Debit Note) | Note Ref (`DN-...` / `CN-...`) | Note Type (`Debit/Credit Note`), Party, Date, Total ₹, Stock Adjusted Yes/No, Status | Source Invoice (`PurchaseInvoice` / `commerce.Invoice`) -> Return Note -> GL/Stock reversal | Items/Reason (Damaged vs Rate Diff), Tax reversal, Stock adjustment flag, Linked Bill & GL Voucher |
| **19** | `credit_note` (`ReturnNote(NoteType.CREDIT)`) | `CN-...` Ref | Customer Name, Original Sales Invoice, Refund/Adjustment ₹, Status | Customer sales return & refund history | Returned items, GST reversal, Customer credit adjustment, Stock IN entry (if returned), GL Voucher |
| **20** | `quotation` (`commerce.Quotation` / `SupplierQuotation`) | Quotation Number | Quote No, Party Name, Date, Total ₹, Expiry/Selected status | RFQ/Inquiry -> Quotation -> Rate Comparison -> PO conversion | Quoted unit prices, MOQ, Lead time, Validity, Conversion to Order link |
| **21** | `rfq` (`ProcurementRFQ`) | `rfq.rfq_number` | RFQ No, Title, Suppliers Invited, Quotes Received, Status | RFQ Timeline (Requisition -> Invited Suppliers -> Quotes -> Winning PO) | Item requirements, Supplier quotation comparison summary, Winner & PO link |
| **22** | `approval` (`ProcurementApproval`) | Document Number (`ORD-...` / `MATCH-...`) | Approval Type, Document, Requested Amount ₹, Requester, Pending/Approved status | Requester -> Threshold Rule -> Pending/Decision/Remarks Timeline -> Document | Full context of item under approval, Rule triggered (e.g. `> ₹50,000` or `Rate Mismatch`), SoD check status, Approve/Reject CTA (only if authorized & `actor != creator`) |
| **23** | `reconciliation` (`ThreeWayMatch` + `BankTransaction` Match) | `match.match_number` or Bank Ref | Match No / Bank Ref, Party/Account, Match Status (`🟢/🟡/🔴`), Variance ₹ | Connected PO -> GRN -> Bill -> Discrepancy -> Resolution -> GL Voucher timeline | Full 3-column comparison / Bank match lines, Plain Hindi mismatch explanation, Audit decision, Debit Note / Confirm CTAs |
| **24** | `business_tenant` (`Owner` / Branch Context) | Business Name / GSTIN | Business Name, GSTIN, Active Financial Period, User Role/Scope | Cross-document summary for current tenant context (read-only profile card) | Company legal profile, GSTIN, Branch/Warehouse list, Active Period lock status (no cross-tenant visibility ever) |

---

## 5. Backend API & Security Architecture (Strict Zero-Leakage)

### A. Unified Tenant-Safe Endpoint Design (Extending `core/services/clickable_service.py`)

Rather than building isolated one-off JSON views across 10 apps, route all global inspection through 3 parameterized, modular endpoints backed by a shared **Global Entity Inspector Registry** (`EntityInspectorService` + `Transaction360Service`):

1. **`GET /api/inspect/preview/<entity_type>/<entity_id>/`** *(Lightweight Hover/Tap Card — Target `< 50ms`, max `2 KB` JSON)*
   - Executes minimal `select_related().only(...)` query scoped to `owner = _get_owner(request)`.
   - Never queries full child timelines or audit logs.
2. **`GET /api/inspect/history/<entity_type>/<entity_id>/`** *(Left History Panel — Paginated `limit=25, cursor=...`)*
   - Returns entity header + balances + connected document tabs (`Orders`, `GRNs`, `Bills`, `Payments`, `Returns`, `Audit`).
   - Enforces per-tab permission filtering: if user lacks `payables.view`, the `Payments` tab returns explicit masked notice `"Aapko payment dekhne ki permission nahi hai"` rather than leaking amounts.
3. **`GET /api/inspect/detail/<entity_type>/<entity_id>/`** *(Center Detail Modal — Full Record + Next Step + Authorized Actions)*
   - Returns structured document fields, line items, related clickable node links, `audit_events` (`AuditLog` / approval stamps), `hindi_summary`, `advanced_meta` (internal PKs, created_at timestamps — **omitted or flagged strictly for admins if policy restricts**), and server-evaluated `allowed_actions` list.

### B. Non-Negotiable Security Guardrails

1. **Canonical Tenant Root (`_get_owner(request)`):**
   - Fix existing `Transaction360Service` and `OmniSearchService` defect where sub-users (`user.owner = tenant`) fail `owner=user` checks: resolve `owner = getattr(request.user, "owner", None) or request.user`.
   - **Zero `owner__isnull=True` fallback** for ordinary tenants (preserving GAP-1 closure).
2. **4-Layer Authorization Check on EVERY Preview / History / Detail Call:**
   - **Authentication + Tenant Scope:** Query `.filter(owner=owner, pk=entity_id)` FIRST -> miss returns controlled **404**.
   - **RBAC / APGS (`user_has_permission`):** Check module-specific view node (e.g., `procurement.invoice.view`, `ledger.voucher.view`, `payables.view`). Missing permission returns **403**.
   - **ABAC (`get_effective_abac_decision`):** Evaluate attribute restrictions (e.g., warehouse/branch restriction for store staff, value limits). Deny returns **403**.
   - **Object & SoD Metadata:** Compute `allowed_actions` server-side AND re-verify permission + `actor != creator` SoD on any action POST. **Hidden UI buttons are never treated as security.**
3. **Supplier Portal Isolation (`@portal_login_required`):**
   - If accessed from Supplier Portal context, expose a dedicated `/portal/api/inspect/...` route (never shared blindly with ERP internal accounts) restricted strictly to `owner=portal_user.owner, party=portal_user.party`, allowing ONLY `purchase_order`, `purchase_invoice`, `grn` summary (received/rejected counts), and own `payment` receipts — **never** internal margins, other suppliers, internal employee notes, or GL vouchers.
4. **Zero Cross-Tenant Leakage Vectors:**
   - **HTML Attributes:** Templates only render `data-entity-id` for records already authorized in the page queryset; hovering/clicking a tampered `data-entity-id` hits server auth and returns generic `"Record not found or access denied"` (no object existence/title leakage in 403 vs 404 messages!).
   - **JSON Cache Keys:** Any client-side memory cache (`Map`) keys strictly by `${currentUserId}:${currentTenantId}:${entityType}:${entityId}` and clears immediately on logout/user switch or WebSocket security/permission change events.
   - **No Server-Side Cross-User Shared Cache Without Tenant/Role Key:** If Redis/LocMem caching is ever added for previews, cache key MUST include `(tenant_id, user_role_hash/permission_version)` so no restricted user inherits an admin's cached payload.

---

## 6. Responsive Layout & Simple Hindi/Hinglish Design

### A. Breakpoint Matrix

| Viewport | Left History Panel | Center Detail Modal | Hover / Tap Preview |
|---|---|---|---|
| **Desktop (`>= 1200px`)** | `420px` left offcanvas (`data-bs-backdrop="false"` when modal open) | Centered in remaining viewport (`left: 436px`) so **both Supplier/Product history and Document modal remain visible together** (`max-width: 920px`, Expand to full-screen `⤢` button available) | Smart positioned floating popover (`320px` width, flips top/bottom/left/right via viewport bounds check) |
| **Tablet (`768px–1199px`)** | `380px` overlay drawer (`backdrop: true`) | `94vw` modal (`z-index: 1065` cleanly overlays drawer; Back/Switch-to-History toggle pill in header) | Floating popover triggered by hover or info icon tap |
| **Mobile (`< 768px`)** | Full-width (`100vw`) slide drawer with large `44px+` back/close header | Full-screen sheet (`modal-fullscreen-sm-down`) with sticky `"← Wapas"` header and bottom sticky primary CTA | **Tap Preview Sheet** (bottom card triggered via tap / subtle `👁` icon; single tap on doc link opens modal/drawer cleanly — zero stuck hover tooltips!) |

### B. Plain Language Micro-Copy (Every Screen & Modal)

- Header Summary Strip answers in bold simple words:
  - **Kis supplier se kharida?** -> *Sharma Traders*
  - **Maal kab aaya?** -> *24 Nov 2026 — GRN-2026-0042 (Main Godown)*
  - **Kitna maal baaki hai?** -> *10 dabbe baaki / Sab aa gaya ✓*
  - **Bill sahi hai ya nahi?** -> 🟢 *Sab Sahi Hai* / 🔴 *Fark Hai (GST 18% vs 5%)*
  - **Kitna paisa diya / dena baaki hai?** -> *₹2,000 Diya • ₹8,000 Dena Baaki*
  - **Action Link:** `"Is transaction ka poora hisaab dekhein →"`
- Status pills ALWAYS include **Icon + Text + High-Contrast Color** (e.g., `<i class="bi bi-check-circle-fill"></i> Sab Sahi Hai` or `<i class="bi bi-exclamation-octagon-fill"></i> Fark Hai — Payment Roka`), never relying on color alone.

---

## 7. Performance, Concurrency & State Preservation Engineering

1. **Debounce + `AbortController`:** Hover preview waits `250ms` before issuing `fetch(..., { signal })`. Moving cursor away cancels any in-flight HTTP request immediately (`abortController.abort()`), preventing network storms on fast table scrolling.
2. **Short-Lived Per-Session LRU Cache + Single WebSocket Invalidation:** Cache up to `40` lightweight previews and `10` recent detail/history responses (`TTL = 45s`) keyed by tenant+user. Subscribe to existing `universal_realtime_erp.js` events (`order`, `invoice`, `voucher`, `payment`, `grn`, `purchase_invoice`) to purge mutated records automatically—zero extra polling loops!
3. **Zero Duplicate API Fetches:** Track in-flight Promise map by `key` so rapid double-clicks await the same fetch rather than firing duplicate requests.
4. **Resilient UI States:** Every Preview, History Drawer, and Center Modal implements 4 explicit views:
   - **Loading:** Skeleton shimmer rows matching final card height (no layout shift).
   - **Empty:** Helpful plain message (e.g., *"Abhi is supplier ka koi pending bill nahi hai"*).
   - **Error (403/404/500/Offline):** Friendly Hindi/English message + `"Dobara Koshish Karein (Retry)"` button on transient network error (no retry loop on 403/404).
   - **Success:** Cached/live structured card.
5. **Strict Same-Page State Preservation:**
   - Never mutate `window.location.pathname` or reload DOM tables unless an in-modal mutation explicitly succeeds (and even then, refresh only the affected row or dashboard widget via AJAX / event hook instead of hard page reload when filters/unsaved forms are open).
   - Optional `history.pushState` hash `#inspect=type:id` supports browser **Back** closing the modal/drawer cleanly without losing table filters, search box text, active tab, page number, scroll `window.scrollY`, or dirty `<input>`/`<textarea>` values!

---

## 8. Frontend Acceptance Criteria

A future implementation passes acceptance ONLY when all 13 checks succeed across Chrome Desktop (`1440px`), Tablet (`768px`), and Mobile (`390x844`):
1. Hovering a clickable PO/Supplier/Invoice renders compact Preview Card in `<=300ms` (with loading skeleton & fast cancellation when cursor leaves before 250ms).
2. Touch devices show tap preview cleanly with zero sticky hover ghosts.
3. Clicking a Supplier/Product opens the **Left History Panel** (`#billentraHistoryDrawer`) with connected timeline & plain Hindi labels.
4. Clicking a Document ID (`ORD-...`, `GRN-...`, `SH-884`, Voucher, Payment, Batch) opens the **Center Detail Modal** (`#billentraDetailModal`) showing human-readable doc numbers (raw DB PKs hidden under collapsed Advanced section).
5. **Dual-panel test:** Invoice Page -> Click Supplier (Left Panel opens) -> Click PO in Left Panel (Center Modal opens alongside Left Panel) -> Click GRN in PO Modal (Center Modal transitions to GRN with `← Wapas PO` button while Left Panel stays open) -> Back (`←`) returns to PO -> Close (`×`) returns to original Invoice Page.
6. Original page **URL, search input, filters, pagination page, active tab, scroll offset, and unsaved draft input** remain 100% preserved after opening and closing panels.
7. Keyboard navigation: `Tab` stays trapped inside open modal (`aria-modal="true"`), `Escape` closes top layer (`Confirm` -> `Preview` -> `Modal` -> `Drawer`), and focus returns cleanly to the triggering link.
8. Screen-reader accessibility: `aria-label`, `role="dialog"`, `aria-live="polite"` for async loading/errors, and icon+text status labels everywhere.
9. Zero cross-tenant leakage in preview, history, detail JSON, DOM attributes, or client cache; unauthorized tampered IDs return `403/404` with zero HTTP 500 and zero console errors.

---

## 9. Phased Implementation Alignment (Phases 11A–11E)

| Phase | Global Clickable & Popup Deliverables Inside Step 11 Roadmap |
|---|---|
| **11A** | Fix `_get_owner(request)` & permission gaps across `Transaction360Service`, `OmniSearchService`, `clickable_service.py`, `views_identity.py`; create `EntityInspectorService` scaffold & registry for all 24 entities. |
| **11B** | Implement `/api/inspect/{preview,history,detail}/<entity_type>/<entity_id>/` endpoints with strict tenant, RBAC, APGS, ABAC, portal scoping, paginated histories, and plain Hindi summary payloads. |
| **11C** | Extend `base_ui.html`, `universal_clickable_tags.py`, and `universal_clickable_content.js` into **Global Dual-Panel Quick Inspect** (Hover/Tap Preview + `#billentraHistoryDrawer` left panel + `#billentraDetailModal` center modal + Back stack + state preservation); convert Step 11 tables & `_procurement_trace_chain.html` to clickable refs; eliminate raw `PO #<pk>` and native `confirm()`. |
| **11D** | Wire global clickable refs inside Master Dashboard `#procurement-supplier-master-hub`, `omni_search_modal.js` results, Supplier Payables, and read-only Portal preview/detail views; integrate WebSocket cache invalidation into `universal_realtime_erp.js`. |
| **11E** | Run full Django security/permission negative tests + Two-Tenant Playwright Desktop/Mobile E2E verifying dual-panel chaining, state preservation, keyboard/ARIA accessibility, and zero console/network leaks. |
