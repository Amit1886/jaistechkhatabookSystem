# Master Transaction Workflow — Phase 3 Repair Plan

**Status: PENDING APPROVAL — no implementation authorized.**

## Recommended canonical path

Use `commerce` as the initial sales document source, `ledger` as the posting engine, and `procurement` as the purchase workflow source. Do not delete or merge legacy `orders`/`billing` models. First build read-only adapters/timeline resolution to identify which legacy records are active.

## Ordered, independently testable phases

1. **Data and tenancy discovery.** After the active lock clears, use an isolated DB to map actual tables/migrations/record distributions and select canonical ownership semantics.
2. **Posting immutability.** Introduce non-destructive void/reversal lifecycle and posting audit links. No destructive deletes of GL/stock records. Prove balanced and idempotent posting.
3. **Sales document relationship layer.** Add additive relationship/timeline records or adapt existing references. Establish source snapshots and user/company permissions.
4. **Order/invoice allocation.** Add an invoice-line/order-line allocation model, migrate compatibly from `Invoice.order` one-to-one, and preserve legacy direct invoices.
5. **Receipt/payment allocation.** Add allocation records with idempotency, remaining-outstanding checks, advance/excess policy, and reversible receipt vouchers.
6. **Guided next-step experience.** Add a reusable non-financial workflow-progress UI: saved document, optional print/share, continue/skip, resume. No print/share side effects.
7. **Credit/debit/return integration.** Link statutory/commercial notes to invoice allocations and reversal vouchers; reconcile stock effects.
8. **Purchase chain closure.** Connect PO/GRN/purchase invoice/supplier-payment records to the same relationship, allocation, ledger, and stock principles.
9. **Universal print/share category audit.** Map every document type to the correct template and test rendering independently of save/posting.
10. **Isolated E2E, concurrency, and browser acceptance.** Run only after database and provider test-safety preconditions pass.

## Database plan

All future migrations must be additive first: new allocations/snapshots/reversal/audit records, backfill only on a disposable copy, validation queries, and an approved production rollout. There must be no active-database migration, table rebuild, dropped field, or historical ledger rewrite in the first implementation batch.

## First implementation batch proposed for approval

**Batch A: canonical-document and accounting-immutability foundation only.** It should contain no UI redesign, no provider integration, no wallet/SMS/RCS changes, and no active DB migration. Acceptance requires migration design review, isolated test DB evidence, invariant tests, and a manual browser checklist.

## Stop conditions

- Active database remains locked or isolated database safety cannot be proven.
- Existing data demonstrates another canonical workflow that conflicts with this plan.
- Ledger/posting changes cannot preserve historical records and reconciliation.
- Tenant/role ownership is ambiguous.

## Approval requested

Approve the canonical-path decision and Batch A scope before any transaction workflow implementation begins.
