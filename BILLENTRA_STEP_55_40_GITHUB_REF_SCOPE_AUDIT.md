# BILLENTRA STEP 55.40 — GITHUB REF SCOPE & HISTORY REWRITE SAFETY AUDIT

**Isolated Rehearsal Repo:** `C:\Users\hp\Pictures\billentra_rewrite_rehearsal_20261204`  
**Original Mirror Backup:** `C:\Users\hp\Pictures\billentra_mirror_backup.git`  
**Local Supplement Bundle:** `C:\Users\hp\Pictures\billentra_local_history_supplement.bundle`  

---

## 1. Final Verdicts

- **Ref Inventory:** **BLOCKED (Sandbox)** — `C:\Users\hp\Pictures\billentra_rewrite_rehearsal_20261204` is outside the sandboxed workspace (`c:\Users\hp\Pictures\gethub project`).
- **Affected Branch Mapping:** **BLOCKED (Sandbox)**
- **Local-only History Isolation:** **PASS (Policy)** — `local-supplement` refs (`refs/remotes/local_supplement/*`) are explicitly excluded from any future GitHub push.
- **Future Push Scope:** **BLOCKED (Pending host ref inventory)**
- **Overall:** **BLOCKED** (by sandbox filesystem boundary on `C:\Users\hp\Pictures\`)

---

## 2. Read-Only Ref-Scope Policy & Residual Exposure Notes

- **Explicitly Excluded from Future Push:** All `refs/remotes/local_supplement/*` refs (including local-only commit `5a66ac777ca9`) must **never** be pushed to `origin` during a history rewrite.
- **Mirror Push Warning:** Do **not** use `git push --mirror` as a rollback or deployment method (it overwrites/deletes all remote refs including PR refs). Push only explicitly mapped `refs/heads/*` and `refs/tags/*`.
- **GitHub Residual Exposure:** GitHub pull-request refs (`refs/pull/*`), forks, collaborator clones, and cached objects may retain historical content until GitHub Support clears caches and collaborators re-clone.

---

## 3. Exact Read-Only Commands for Normal Windows PowerShell

```powershell
$iso = "C:\Users\hp\Pictures\billentra_rewrite_rehearsal_20261204"
git -C $iso show-ref
foreach ($c in @("5a66ac777ca9","e1294e699d72","5f9e71fdd213","382badd90dc7","2b4cf0d30039","a8f5c844e3df")) {
    Write-Host "=== $c ==="
    git -C $iso for-each-ref --contains=$c --format="%(refname)"
}
```
