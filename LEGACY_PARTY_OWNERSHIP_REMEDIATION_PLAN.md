# LEGACY PARTY OWNERSHIP REMEDIATION PLAN

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Status:** Planned (Data untouched during P0 code-only remediation)  

---

## 1. Current State of Ownerless Party Records

Read-only inspection of `db.sqlite3` (`khataapp_party`) confirmed five `Party` records with `owner_id = NULL`:

| Party ID | Name | Type | Mobile | Referenced By | Origin |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **2** | `Rahul Verma (Demo)` | `customer` | `9876543210` | `Transaction [1]`, `Order [1]` (`owner_id=5`, `crm360demo`), `Quotation [1]`, `LedgerAccount [32]`, `LedgerEntry` (13 rows) | `crm/management/commands/seed_crm_360_demo.py` |
| **23** | `Step7 Customer No Owner` | `customer` | `9999900003` | `OfflineMessage [8]` | Step 7 negative/fallback test fixture |
| **91** | `Acme Alpha Customer` | `customer` | `9988776655` | `OfflineMessage [15]`, `PortalUser (id=7, acme_cust_501)` | Customer Portal demo fixture |
| **92** | `Rival Beta Customer` | `customer` | `9911223344` | `OfflineMessage [16]`, `PortalUser (id=8, rival_cust_501)` | Customer Portal multi-tenant test fixture |
| **93** | `Apex Premier Client` | `customer` | `9876543210` | `PortalUser (id=9, apex_client_502)` | Customer Portal demo fixture |

---

## 2. Immediate Mitigation (Completed in P0 Fix)

- Removed `owner__isnull=True` and `party__owner__isnull=True` fallbacks in `khataapp/views.py` (`party_view` and `transaction_view`).
- Normal authenticated tenants now receive **HTTP 404** when requesting any of these 5 records or `Transaction ID=1`.
- Superusers retain read access for administrative inspection.

---

## 3. Recommended Future Data Remediation (Separate Controlled Migration)

When authorized to modify database records in a dedicated maintenance window:

1. **Backup `db.sqlite3`** before any update.
2. **Party ID=2 (`Rahul Verma (Demo)`):**
   - Backfill `owner_id = 5` (`crm360demo`), matching `Order ID=1` and `Invoice ID=1` (`INV-DEMO-001`).
   - Verify `seed_crm_360_demo.py` always sets `owner` when seeding or updating Party records.
3. **Party IDs 23, 91, 92, 93:**
   - Assign `Party IDs 91, 92, 93` to their respective portal demo/test tenant owners (matching `PortalUser` tenant links), or mark `is_active=False` / archive if no longer needed.
   - Archive or delete `Party ID=23` (`Step7 Customer No Owner`) after confirming `OfflineMessage [8]` is only a test artifact.
4. **Schema Guardrail (Optional Post-Backfill):**
   - Once `Party.objects.filter(owner__isnull=True).count() == 0` in all environments, consider enforcing non-null `owner` at the model/validation layer for new `Party` creations.
