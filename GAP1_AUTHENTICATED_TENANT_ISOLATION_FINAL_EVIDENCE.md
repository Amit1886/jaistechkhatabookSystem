# GAP-1 AUTHENTICATED TENANT ISOLATION — FINAL EVIDENCE

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production` (`HEAD`: `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`)  
**Audit Mode:** Strict Read-Only Verification (Isolated Ephemeral Copy of `db.sqlite3`)  

---

## 1. Code Inspection (`khataapp/views.py`)

Verified directly in `khataapp/views.py`:

- **`transaction_view` (lines 215–221):**
  ```python
  @login_required
  def transaction_view(request, id):
      if request.user.is_superuser:
          txn = get_object_or_404(Transaction.objects.select_related("party"), id=id, is_deleted=False)
      else:
          txn = get_object_or_404(Transaction.objects.select_related("party"), id=id, party__owner=request.user, is_deleted=False)
      return render(request, "khataapp/transaction_view.html", {"txn": txn})
  ```
- **`party_view` (lines 384–390):**
  ```python
  @login_required
  def party_view(request, party_id):
      if request.user.is_superuser:
          party = get_object_or_404(Party, id=party_id)
      else:
          party = get_object_or_404(Party, id=party_id, owner=request.user)
  ```
- **Pattern Scan:** `Select-String -Path "khataapp/views.py" -Pattern "owner__isnull"` returned **0 matches**. Neither `owner__isnull=True` nor `party__owner__isnull=True` exists anywhere in `khataapp/views.py`.

---

## 2. Mandatory Two-Tenant & Superuser Test Matrix

Executed via Django `test.Client` with authenticated sessions on an isolated ephemeral copy of `db.sqlite3`:

| Scenario | URL | Observed HTTP Status | Leaked Data in HTML | Verdict |
| :--- | :--- | :---: | :--- | :---: |
| Tenant A opens own Party | `/app/party/view/409/` | **200** | Own record only (`Audit Tenant A Party`, `Tenant A Secret Note`) | **PASS** |
| Tenant B opens Tenant A Party | `/app/party/view/409/` | **404** | None (`leaked=[]`) | **PASS** |
| Tenant A opens own Transaction | `/app/transactions/view/89/` | **200** | Own record only (`Audit Tenant A Party`, `Tenant A Secret Note`) | **PASS** |
| Tenant B opens Tenant A Transaction | `/app/transactions/view/89/` | **404** | None (`leaked=[]`) | **PASS** |
| Tenant A opens ownerless legacy Party ID 2 | `/app/party/view/2/` | **404** | None (`leaked=[]`) | **PASS** |
| Tenant B opens ownerless legacy Party ID 2 | `/app/party/view/2/` | **404** | None (`leaked=[]`) | **PASS** |
| Tenant A opens ownerless legacy Party ID 23 | `/app/party/view/23/` | **404** | None (`leaked=[]`) | **PASS** |
| Tenant B opens ownerless legacy Party ID 23 | `/app/party/view/23/` | **404** | None (`leaked=[]`) | **PASS** |
| Tenant A opens ownerless legacy Party ID 91 | `/app/party/view/91/` | **404** | None (`leaked=[]`) | **PASS** |
| Tenant B opens ownerless legacy Party ID 91 | `/app/party/view/91/` | **404** | None (`leaked=[]`) | **PASS** |
| Tenant A opens ownerless legacy Party ID 92 | `/app/party/view/92/` | **404** | None (`leaked=[]`) | **PASS** |
| Tenant B opens ownerless legacy Party ID 92 | `/app/party/view/92/` | **404** | None (`leaked=[]`) | **PASS** |
| Tenant A opens ownerless legacy Party ID 93 | `/app/party/view/93/` | **404** | None (`leaked=[]`) | **PASS** |
| Tenant B opens ownerless legacy Party ID 93 | `/app/party/view/93/` | **404** | None (`leaked=[]`) | **PASS** |
| Tenant A opens ownerless Transaction ID 1 | `/app/transactions/view/1/` | **404** | None (`leaked=[]`) | **PASS** |
| Tenant B opens ownerless Transaction ID 1 | `/app/transactions/view/1/` | **404** | None (`leaked=[]`) | **PASS** |
| Superuser authorized inspection (Party ID 2) | `/app/party/view/2/` | **200** | Admin view (`Rahul Verma (Demo)`) | **PASS** |
| Superuser authorized inspection (Transaction ID 1) | `/app/transactions/view/1/` | **200** | Admin view (`Rahul Verma (Demo)`) | **PASS** |

---

## 3. Conclusion

GAP-1 backend and template-rendered tenant isolation is **VERIFIED PASS**. Ordinary tenants are strictly isolated to their own records (`owner=request.user` / `party__owner=request.user`), cross-tenant and ownerless legacy access returns controlled HTTP 404 with zero leaked HTML, and superuser administrative inspection remains intact.
