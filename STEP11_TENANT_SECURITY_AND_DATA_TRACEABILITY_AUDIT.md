# STEP 11 — TENANT SECURITY, ACCESS CONTROL & COMPLETE DATA TRACEABILITY AUDIT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Security Baseline:** GAP-1 & GAP-2 Unique Business ID Remediation Preserved (`34/34` Frontend Acceptance Passed)  
**Audit Mode:** Strict Read-Only  

---

## 1. End-to-End Business Traceability Model (Non-Negotiable Chain)

Every Rupee paid and every Stock unit stored MUST trace cleanly both **forward** (`Business -> Payment`) and **backward** (`Payment -> Business`):

```text
[1] Business / Tenant (owner = User root)
     └── Isolated by Unique Business ID & strict queryset scoping (NO owner__isnull fallback)
          │
[2] Supplier (khataapp.Party: party_type='supplier', owner=owner)
     └── Linked LedgerAccount + GSTIN + Credit Terms + PortalUser
          │
[3] Purchase Order (commerce.Order: order_type='PURCHASE', ORD-...)
     └── OrderItem (Product, Ordered Qty, Tay Rate, GST%) + ProcurementApproval (Tiered SoD)
          │
[4] Goods Receipt & Quality Check (procurement.GoodsReceiptNote: GRN-..., Warehouse)
     └── GoodsReceiptItem (Accepted, Rejected, Damaged, Hold)
     └── ProductBatch (Batch No, Expiry, Warehouse) -> warehouse.Stock & StockLedger (IN)
          │
[5] Supplier Bill (procurement.PurchaseInvoice + PurchaseItem + InvoiceSource Attachment)
     └── External Supplier Bill No + Internal Bill ID + Direct FK/M2M to PO & GRNItem(s)
          │
[6] Three-Way Match & Exception Gate (procurement.ThreeWayMatch + MatchDiscrepancy)
     └── Reconciles PO vs GRN(s) vs Bill (Qty, Rate, GST%, Freight, Discount, Duplicate Check)
     └── Green Auto / Red Hold -> Manager Exception Approval (SoD enforced) -> Debit Note
          │
[7] General Ledger & Supplier Payables (LedgerTransaction -> SupplierPayment -> Clearing)
     └── Single balanced GL Voucher (Purchase + Input GST Cr Supplier AP) [Closed-Period Protected]
     └── khataapp.SupplierPayment + SupplierAdvanceAdjustment linked to PurchaseInvoice
```

### Mandatory Traceability Rules
1. **No Orphan Stock:** Stock only increases at Step 4 (`GoodsReceiptNote.accept_grn` -> `StockLedger`), never blindly on bill upload.
2. **No Duplicate GL Liability:** Purchase GL (`LedgerTransaction` `PURCHASE_INVOICE`) posts **exactly once** — either through Step 6 (`ThreeWayMatchingService.approve_and_post_financials`) OR a clearly unified non-duplicating rule (`commerce.Invoice` signal must NEVER double-post the same supplier bill!).
3. **Human-Readable Numbers Everywhere:** UI and audit logs must always reference Business code, Supplier code, `ORD-...`, `GRN-...`, Supplier `invoice_number`, `MATCH-...`, Voucher ref, and Payment/UTR ref — never raw SQLite PKs (`PO #481`).

---

## 2. Security, RBAC, APGS, ABAC & Segregation of Duties (SoD) Audit

### A. Verified Current Vulnerabilities in Step 11 / Automation Files

| ID | File & Line | Verified Vulnerability / Gap | Exploitation / Failure Mode | Required Fix Before Implementation |
|---|---|---|---|---|
| **SEC-01** | `procurement/automation_api_views.py:77` (`PurchaseDraftRetrieveAPI.get_object`) | Raises `permissions.PermissionDenied("Not allowed.")` where `permissions` is `rest_framework.permissions` (which has **NO `PermissionDenied`** attribute!). | Cross-tenant `GET /api/procurement/drafts/<id>/` throws **`AttributeError` -> HTTP 500** instead of HTTP 403/404! (Identical to fixed GAP-2 bug.) | Replace with `from rest_framework.exceptions import PermissionDenied` or return 404/403 via tenant-scoped `get_object_or_404`. |
| **SEC-02** | `procurement/automation_api_views.py:56-107` | Uses `owner=request.user` directly rather than canonical tenant root `_get_owner(request)`. Also bypasses staff/admin check consistently only on `is_staff`. | Sub-users/team members of a tenant business (`user.owner = tenant`) cannot see/approve their business's OCR drafts; multi-user team collaboration breaks. | Standardize every view & API on canonical tenant resolver `_get_owner(request)` + granular permission check (`APGS` + `ABAC`). |
| **SEC-03** | `procurement/views_grn_workflow.py:390-540` | All Step 10/11 matching views (`three_way_match_dashboard`, `perform_three_way_match`, `match_detail`, `exception_queue`, `resolve_match_exception`, `post_match_financials`, `posting_history`) use **ONLY `@login_required`**! | Any lowest-privilege logged-in clerk or sales rep under the same business (`user.owner = tenant`) can access matching, approve exceptions, and **post financial GL vouchers**! | Gate every view & API with explicit permission decorators combining `Role` + `APGS user_has_permission` + `ABAC get_effective_abac_decision`. |
| **SEC-04** | `procurement/grn_workflow_service.py:701-843` (`resolve_exception`, `approve_and_post_financials`) | **Zero Segregation of Duties (SoD)!** A user who created the PO, received the GRN, or entered/uploaded the inflated `PurchaseInvoice` can call `resolve_exception(match_id, authorized_by=request.user)` on their own exception! | Fraud risk: staff can enter a bogus ₹50,000 rate hike and self-approve it with 1 click. | Enforce service-level SoD (mirroring `PurchaseOrderService.approve_purchase_order`): `approver != invoice.created_by` and `approver != match.created_by` (configurable Owner/Super-Admin exception ONLY when explicitly logged as sole-proprietor override). |
| **SEC-05** | `accounts/roles.py:38-40` | `get_user_role` defaults any active non-staff user without explicit Django Groups to **`Role.ADMIN`** for backward compatibility. | If future code checks ONLY `Role.ADMIN` instead of APGS + ABAC, a newly added sub-user without groups gets full admin access! | **Never** authorize Step 11 approvals via `Role` alone; require explicit APGS node + ABAC policy check (with clean owner-account handling for single-owner shops). |
| **SEC-06** | `procurement/models.py` (`PurchaseInvoice`) | No `created_by` / `updated_by` / `approved_by` / `cancelled_by` audit fields on `PurchaseInvoice`, and no unique constraint on `(owner, supplier, normalized_invoice_no)`. | Impossible to enforce SoD against bill creator or trace who modified/confirmed a bill before posting. | Add `created_by`, `approved_by`, `approved_at`, `normalized_invoice_number` + `UniqueConstraint` (filtered to non-cancelled statuses). |
| **SEC-07** | `portal/views.py` + File Uploads (`InvoiceSource.file` / bill attachment) | Supplier portal currently queries `commerce.Invoice` (scoped by `owner=portal_user.owner, party=portal_user.party`). Uploaded bill files must also prevent path traversal, oversized/executable uploads, and cross-tenant media access. | Unauthorized mime types or unauthenticated direct URL guessing of supplier bill PDFs/images if stored without tenant check. | Enforce strict extension/MIME/size whitelist (`PDF, JPG, PNG, WEBP`, max `10 MB`) and serve Step 11 bill attachments through tenant-authenticated download views (plus portal check for supplier's own bill). |
| **SEC-08** | `ThreeWayMatchingService.perform_match` (`views_grn_workflow.py`) | Accepts `purchase_order_id`, `goods_receipt_id`, `purchase_invoice_id` from POST data; `perform_match` checks `owner`, which prevents cross-tenant IDOR on PO/GRN/Invoice — **preserve!** However, missing `select_for_update()` allows race conditions, and raw `str(ex)` leaks exception messages on UI. | Race conditions on concurrent POST; internal exception messages shown to browser. | Keep strict `owner=owner` query filtering on every single FK lookup (IDOR-proof), add `select_for_update()`, and return sanitized user messages. |

---

## 3. Proposed Permission Matrix (APGS + ABAC + SoD)

| Action (Hindi / Business Label) | Proposed APGS Node | Shopkeeper (Sole Owner) | Store / Godown Staff | Purchase / Billing Clerk | Manager / Accountant | Supplier Portal User |
|---|---|---|---|---|---|---|
| **View Bills & Match Trace** (*Bill & Hisaab Dekho*) | `procurement.invoice.view` | Allow | Allow (own warehouse scope via ABAC) | Allow | Allow | **Own bills only** (`owner` + `party`) |
| **Enter / Upload Bill** (*Naya Bill Dalen*) | `procurement.invoice.create` | Allow | Optional / Deny | **Allow** | Allow | Upload Draft ONLY (if enabled by owner) |
| **Run Auto-Match** (*Hisaab Milao*) | `procurement.match.run` | Allow | Read-Only | **Allow** | Allow | View own status only |
| **Create Debit Note / Raise Hold** (*Katauti / Bill Roko*) | `procurement.invoice.dispute` | Allow | Flag damaged/short only | Flag Hold / Draft Debit Note | **Approve & Issue** | View Dispute Note only |
| **Approve Mismatch Exception** (*Fark ki Manzoori*) | `procurement.match.approve_exception` | **Allow** | **DENY** | **DENY (SoD!)** | **Allow (SoD: not creator; ABAC max limit)** | **DENY** |
| **Confirm & Post to Khata** (*Pakka Confirm Karo*) | `procurement.invoice.post` | **Allow** | **DENY** | **DENY** (unless Green Auto-Match & explicitly granted) | **Allow** | **DENY** |
| **Release Payment** (*Payment Karo*) | `payables.supplier_payment.create` | **Allow** | **DENY** | **DENY** | **Allow (Blocked if Match Hold)** | View Payment Receipts only |

> **Small Shop Usability Rule (Critical):** A single-person shopkeeper who owns their account (`request.user == owner`, no separate manager user exists) must **not** get locked out of approving an exception on their own shop! SoD enforces `creator != approver` whenever `bill.created_by != owner` (sub-user team workflow), and prompts a clear **"Owner Confirmation Pin / Second Check Reason"** if the sole owner approves their own entry — preserving **both** enterprise SoD and 1-person shop simplicity.
