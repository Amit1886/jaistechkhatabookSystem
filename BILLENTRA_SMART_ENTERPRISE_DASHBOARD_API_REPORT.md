# Smart Enterprise Dashboard API — Current State and Safe Batch 1

## Current API

Endpoint: `/api/enterprise/dashboard/`, URL name `enterprise-dashboard-api`.

It delegates to the existing mobile/bootstrap service. It is role-aware only to the extent supplied by that bootstrap service; it is not a source-of-truth business analytics aggregation API. Batch 1 added explicit `IsAuthenticated` access control.

## Not implemented (intentionally)

No new summary/alert/recommendation endpoint was fabricated. The requested sales, receivables, payables, inventory valuation, outstanding balances, profit, campaign failures, and reconciliation metrics originate in different models with distinct owner/company/tenant contracts. Combining them without a verified canonical tenant scope risks cross-tenant exposure and misleading financial numbers.

## Required next safe implementation

1. Define a read-only aggregation service using `resolve_business_owner()` and each model's authoritative ownership field.
2. Return a stable `summary`, `alerts`, `recommendations`, and `meta` shape, omitting unavailable metrics rather than returning invented zeros.
3. Use only deterministic rule-based alerts until an approved AI service exists.
4. Validate API permission, cross-owner isolation, empty state, source calculation, and widget visibility with fresh isolated test data.
5. Reuse existing widget/workspace models for preference ordering only after their ownership contract is verified.

Status: **CONDITIONAL**. Authentication improvement is implemented; business-intelligence aggregation is a pending safe batch.
