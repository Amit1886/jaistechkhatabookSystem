# Phase 14C — Increment 4: Production Rollback Plan

**Date:** 2026-11-15  
**Target:** Production Rollback, Disaster Recovery & Fail-Safe Contingency Procedures  
**Classification:** COMPLETE  

---

## 1. Executive Summary
This document establishes the official rollback plan and operational safeguards to be executed if an issue is encountered during a future production deployment.

---

## 2. Rollback Triggers
A rollback must be initiated immediately if any of the following occur during deployment:
1. Application fails to start or continuously crashes (`CrashLoopBackOff` in container cluster).
2. Django system check (`python manage.py check`) fails on the production host.
3. Database migrations fail midway or cause deadlock on critical tables (`Invoice`, `Payment`, `Wallet`).
4. Financial baseline invariant drift is detected (> 0.00% variance).
5. Unauthenticated users are able to access protected tenant routes.

---

## 3. Step-by-Step Rollback Procedures

### 3.1 Container / Application Version Rollback
1. **Traffic Diversion:** Divert ingress traffic to the previous stable release container image or maintenance page.
2. **Revert Deployment:**
   - On Docker Compose: `docker-compose -f docker-compose.prod.yml down && docker-compose -f docker-compose.prod.yml up -d app_stable`
   - On Kubernetes: `kubectl rollout undo deployment/jaistech-erp-backend`
   - On Render / PaaS: Re-deploy the previous successful commit SHA (`b05a93ef`).

### 3.2 Database Migration Rollback Procedure
1. Identify the last stable migration node before deployment:
   ```bash
   python manage.py showmigrations
   ```
2. Revert unapplied/faulty app migrations back to the previous target:
   ```bash
   python manage.py migrate <app_name> <previous_migration_name>
   ```
3. If schema corruption occurred, restore from pre-deployment snapshot:
   ```bash
   pg_restore -v --clean --no-acl --no-owner -h $PGHOST -U $PGUSER -d $PGDATABASE /backups/pre_deploy_snapshot.dump
   ```

### 3.3 Post-Rollback Integrity Verification
Immediately run the non-destructive financial baseline verification script:
```bash
python scripts/step53_financial_audit.py
```
Assert that all 144 invoices, 155 payments, 9 wallets, and ₹8,663.80 wallet balance match the baseline exactly.

---

## 4. Verdict
**STATUS: PASS.**  
Comprehensive, automated, and manual rollback procedures are established.

