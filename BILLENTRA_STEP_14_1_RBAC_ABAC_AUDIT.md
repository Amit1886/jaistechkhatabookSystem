# BILLENTRA STEP 14.1 — RBAC & ABAC AUDIT
- `@login_required` and `billing.permissions.feature_required` enforce authentication and plan entitlements server-side.
- `UserPrintTemplate` and `PrintTemplate.created_by` / `owner_user_id` enforce user and tenant isolation (`test_09_tenant_isolation_private_templates` & `test_authenticated_preview_and_save_isolation` PASS).
- Admin publishing (`admin_document_templates`) is gated by `@user_passes_test(lambda u: u.is_staff or u.is_superuser)` and does not overwrite user selections (`test_07_08_admin_publish_does_not_overwrite_user_assignment` PASS).
