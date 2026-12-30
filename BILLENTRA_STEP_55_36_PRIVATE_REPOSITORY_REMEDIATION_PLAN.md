# BILLENTRA STEP 55.36 — PRIVATE GITHUB REPOSITORY CREDENTIAL EXPOSURE REMEDIATION PLAN

**Project:** Billentra ERP / JaisTech KhataBook  
**Branch:** `phase2-design-production`  
**Remote:** `origin` (`https://github.com/Amit1886/jaistechkhatabookSystem.git`, **PRIVATE**)  
**Mode:** Strictly Read-Only Planning  
**Final Verdict:** **PASS** (Complete remediation plan prepared; no remediation executed)

---

## 1. Affected Commits & Refs

- **Affected commits (Step 55.34):** `5a66ac777ca9`, `e1294e699d72`, `5f9e71fdd213`, `382badd90dc7`, `2b4cf0d30039`, `a8f5c844e3df`.
- **Remote-tracking refs (Step 55.35):** `origin/main` and `origin/backup-main-before-local-push-20260604` (5 of 6 commits reachable; `5a66ac777ca9` not in local remote-tracking refs).
- **Local branch:** `phase2-design-production`.

---

## 2. Credential Rotation Scope & Private Repository Risk

- **Private Repository Risk:** Low-to-Moderate (repository is private, staging admin password is already rotated, and `accounts/signals.py` + `accounts/apps.py` no longer provision or reset default credentials).
- **Rotation Scope:** Any other environment (local dev, QA, CI, or legacy deployments) that ever ran `migrate` with the former `create_default_superadmin` signal **must** rotate its superadmin password via `python manage.py changepassword <admin_username>`.

---

## 3. History Rewrite Recommendation (`git-filter-repo`)

- **Recommendation:** Optional for a private repository once all environment passwords are rotated; **recommended** if strict secret-hygiene or future repo sharing is planned.
- **Tooling:** `git filter-repo --replace-text expressions.txt` (replacing only the former hardcoded default password literal with `[REDACTED]`), executed on a fresh `--mirror` clone—never on the active working tree with uncommitted work.
- **Pre-Rewrite Backup & Rollback:**
  1. Create a full `git clone --mirror` backup outside the workspace before any rewrite.
  2. Rollback: `git push --mirror` from the pre-rewrite mirror backup if needed.

---

## 4. Collaborator Coordination & GitHub Residual Exposure

- **Coordinated Force-Push:** Requires `git push --force --all` and `git push --force --tags` on `origin` during a scheduled freeze window. All collaborators must re-clone (or `git fetch && git reset --hard origin/<branch>`) and never merge old pre-rewrite branches back.
- **GitHub Residual Exposure:** Pull request diffs, cached views, GitHub forks, and local/CI caches may still retain historical blobs; contact GitHub Support to clear cached PR/commit views if full purge is required.

---

## 5. Post-Remediation Verification Plan

```powershell
git log --all -S "<former_default_password>" --oneline   # Expected: 0 results
git status --short                                       # Confirm clean/expected state
```
- **Safety:** Strictly read-only; no Git refs, files, accounts, or databases were modified in this step.
