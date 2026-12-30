# UNIQUE ID GAP-1: Ownerless Party & Transaction Access Security Fix

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Base HEAD:** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`  
**Priority:** P0 Security Remediation  
**File Modified:** `khataapp/views.py`  

---

## 1. Vulnerability Summary (GAP-1)

Two view functions in `khataapp/views.py` contained an insecure fallback query (`owner__isnull=True` / `party__owner__isnull=True`) that allowed any authenticated non-superuser tenant to access legacy ownerless `Party` records (e.g., Party IDs `2, 23, 91, 92, 93`) and any `Transaction` linked to those parties (e.g., Transaction ID `1`) by guessing or tampering with URL IDs.

- **Affected Routes:**
  - `/app/transactions/view/<int:id>/` → `khataapp.views.transaction_view`
  - `/app/party/view/<int:party_id>/` → `khataapp.views.party_view`

---

## 2. Before vs. After Code

### A. `khataapp/views.py` — `transaction_view` (lines 215–221)

**Before (Vulnerable):**
```python
@login_required
def transaction_view(request, id):
    txn = Transaction.objects.select_related("party").filter(id=id, party__owner=request.user, is_deleted=False).first()
    if not txn:
        txn = Transaction.objects.select_related("party").filter(id=id, party__owner__isnull=True, is_deleted=False).first()
    if not txn:
        raise Http404("Transaction not found")
    return render(request, "khataapp/transaction_view.html", {"txn": txn})
```

**After (Secured):**
```python
@login_required
def transaction_view(request, id):
    if request.user.is_superuser:
        txn = get_object_or_404(Transaction.objects.select_related("party"), id=id, is_deleted=False)
    else:
        txn = get_object_or_404(Transaction.objects.select_related("party"), id=id, party__owner=request.user, is_deleted=False)
    return render(request, "khataapp/transaction_view.html", {"txn": txn})
```

### B. `khataapp/views.py` — `party_view` (lines 384–390)

**Before (Vulnerable):**
```python
@login_required
def party_view(request, party_id):
    party = Party.objects.filter(id=party_id, owner=request.user).first()
    if not party:
        party = Party.objects.filter(id=party_id, owner__isnull=True).first()
    if not party:
        raise Http404("Party not found")
```

**After (Secured):**
```python
@login_required
def party_view(request, party_id):
    if request.user.is_superuser:
        party = get_object_or_404(Party, id=party_id)
    else:
        party = get_object_or_404(Party, id=party_id, owner=request.user)
```

---

## 3. Security Guarantees & Data Protection

1. **Non-superuser tenants** are strictly scoped to `owner=request.user` / `party__owner=request.user`. Any attempt to access another tenant's record or an ownerless legacy record returns **HTTP 404**.
2. **Superusers** retain explicit administrative access to inspect any record, including unassigned legacy records, without breaking admin workflows.
3. **Unauthenticated requests** are redirected to `/accounts/login/` by `@login_required`.
4. **No database records were altered:** Legacy `Party` IDs `2, 23, 91, 92, 93` and their `owner_id` values remain untouched in `db.sqlite3`.
