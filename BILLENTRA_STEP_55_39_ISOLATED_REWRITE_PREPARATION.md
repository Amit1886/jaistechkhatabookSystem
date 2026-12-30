# BILLENTRA STEP 55.39 — ISOLATED GIT HISTORY REWRITE PREPARATION & SECRET REDACTION REHEARSAL

**Project:** Billentra ERP / JaisTech KhataBook  
**Branch:** `phase2-design-production`  
**HEAD:** `fa15a2434c66e06d0ce858ef89fb39a211cdc637`  

---

## 1. Separate Verdicts

- **Backup Inputs:** **BLOCKED (Sandbox)** — `C:\Users\hp\Pictures\billentra_mirror_backup.git` returned `True`, but `C:\Users\hp\Pictures\billentra_local_history_supplement.bundle` returned `Access is denied` in the sandboxed shell (outside workspace `c:\Users\hp\Pictures\gethub project`).
- **Isolated Clone:** **BLOCKED (Sandbox)** — Not created because the bundle input is inaccessible from the sandbox.
- **Commit Coverage:** **NOT TESTED** in isolated clone (prior Step 55.35/55.37 local repo checks remain valid).
- **Redaction Preparation:** **READY (Plan)** — `git filter-repo --replace-text` targeting only the former hardcoded default password literal is ready for host execution.
- **Original Workspace Preserved:** **PASS** — Active workspace and linked worktree `phase2-payment-release-20261016` untouched.
- **Overall:** **BLOCKED** (by sandbox filesystem boundary on `C:\Users\hp\Pictures\`)

---

## 2. Exact Commands for Normal Windows PowerShell

Run these in **normal Windows PowerShell** to complete Step 55.39 without touching the original repo or backups:
```powershell
# 1. Verify backup inputs
git -C "C:\Users\hp\Pictures\billentra_mirror_backup.git" fsck --full
git bundle verify "C:\Users\hp\Pictures\billentra_local_history_supplement.bundle"

# 2. Create isolated working copy
$iso = "C:\Users\hp\Pictures\billentra_rewrite_rehearsal_20261204"
git clone --mirror "C:\Users\hp\Pictures\billentra_mirror_backup.git" $iso
git -C $iso show-ref

# 3. Inspect bundle refs & check 6 affected commits in isolated clone
git bundle list-heads "C:\Users\hp\Pictures\billentra_local_history_supplement.bundle"
git -C $iso fetch "C:\Users\hp\Pictures\billentra_local_history_supplement.bundle" "refs/heads/*:refs/remotes/local_supplement/*"
foreach ($c in @("5a66ac777ca9","e1294e699d72","5f9e71fdd213","382badd90dc7","2b4cf0d30039","a8f5c844e3df")) {
    Write-Host "=== $c ==="
    git -C $iso branch -a --contains $c
}
```
- **Collaboration & Freeze Note:** Currently solo developer; future team collaboration requires a coordinated repository freeze before any future `git filter-repo` + force-push, plus review of GitHub PR refs/forks/CI caches.
