# BILLENTRA Batch B — Quotation to Order Repair Plan

**Proposed status:** Ready for approval

This is a design-only repair plan. Implementation must wait for explicit approval.

## Recommended implementation approach

Use one canonical service as the only conversion implementation:

`convert_quotation_to_order(*, quotation_id, owner, actor, allow_edit=True) -> Order`

The interactive view should call the service, then render/edit the newly converted order. The admin action should call the same service with the same tenant checks and idempotency contract. Standalone order creation must use a separate branch and must not invoke quotation conversion.

## Idempotency contract

Recommended:

- Exactly one order may reference a quotation.
- Repeated conversion returns the existing order if the quotation already has `converted_order`.
- Do not create, mutate or duplicate order items on an idempotent retry.
- Add a database constraint:
  - partial unique constraint on `Order.quotation` where `quotation IS NOT NULL`, or
  - change `Order.quotation` to a `OneToOneField` through an approved migration.
- Add a quote-level conversion actor/timestamp:
  - `converted_at`
  - `converted_by`

Because existing data may contain multiple orders for a quotation, perform a migration safety check before creating a uniqueness constraint. Do not add a forced cleanup or backfill. If duplicates already exist, approval is required for a separate reconciliation policy.

## Item copy contract

For every eligible quotation item, copy a snapshot into an independently editable order item:

- source quotation item ID
- product ID
- raw product name/description snapshot
- quantity
- unit/quantity unit
- rate
- discount amount and/or percentage
- tax percent
- line total snapshot
- warehouse

Recommended additive fields on `OrderItem`:

- `source_quotation_item` nullable `ForeignKey(QuotationItem, SET_NULL)`
- `source_description`
- `source_unit`
- `source_line_total`

Do not alter the original `QuotationItem` rows. Editing/deleting order items must update only order totals and must never update quotation totals or items.

## Decimal quantity decision

The implementation must not truncate quotation quantities.

Options:

1. Change `OrderItem.qty` from integer to `Decimal(14,2)`, matching `QuotationItem.qty`, and update all quantity arithmetic/forms.
2. Reject a conversion if a quote quantity is not a whole number and provide an explicit unsupported-case response.

Recommendation: option 1 because the quote model already represents fractional quantities. This migration requires a compatibility check for existing order data and views.

## Discount and tax contract

Define one canonical set of rules before implementation:

- Quotation line totals remain the stored snapshot.
- Order line items may be edited.
- Order quantity/rate/discount/tax fields determine new order totals.
- Any flat or percentage discount must use an explicit, documented field or rule.
- Order-wide GST and per-line tax must not calculate twice.
- Totals must be recalculated once in a service after all order items are final.
- Prevent negative tax, discount and total values.

## Tenant and actor security

For every conversion:

- Verify `Quotation.party.owner_id == owner.id`.
- Verify `performed_by.id == owner.id`, or an approved superuser/agent policy.
- Verify every product owner equals owner.
- Verify party owner equals owner.
- Require explicit warehouse ownership or reject the cross-tenant warehouse relationship.
- Return tenant-safe errors and never leak another tenant's quotation, party or product.
- Apply the same rules to UI, admin and service entry points.

The existing warehouse model has no owner field; use a scoped inventory owner design or establish and document a validated global-warehouse policy before conversion.

## Service design

Create or replace a service in `commerce/services/quotations.py` to own:

- tenant validation
- status and expiry validation
- row locking
- idempotency
- item snapshot copy
- order totals recalculation
- quotation status/audit update
- transaction atomicity
- rollback on any validation or creation failure

Do not perform partial writes before all source rows and quantities are validated.

## UI design

Integrate without duplicating screens:

- Retain `quotation_detail` as the final approval and conversion entry.
- When Convert is selected:
  - redirect to `add_order` with `quotation_id`
  - prefill independent order item records
  - clearly identify the source quotation number
  - allow add/remove/edit
- Save Order:
  - convert atomically
  - remain on the order detail page
- After save, show optional Print and Share actions plus a neutral Skip action.
- Skip must return directly to order detail or order list and must not change the order or source quote.
- Do not add invoice or payment navigation to this batch.

## File-by-file implementation plan

1. `commerce/models.py`
   - Add or adjust conversion fields and constraints only.
   - Change item quantity to decimal only if migration compatibility is approved.
   - Optionally add source snapshot fields.

2. `commerce/migrations/...`
   - Additive migration only.
   - Include duplicate existing-data detection before a uniqueness constraint.
   - No historical data rewrite or stock/ledger backfill.

3. `commerce/services/quotations.py`
   - Consolidate interactive/admin conversion through one tenant-safe atomic service.
   - Preserve exact copy and idempotency behavior.

4. `commerce/views.py`
   - Remove/replace duplicated direct conversion logic in `add_order`.
   - Route both conversion entry points through the service.
   - Add consistent permission and plan checks.

5. `commerce/admin.py`
   - Call the canonical service with tenant-safe actor validation.

6. `commerce/urls.py`
   - Reuse existing routes; no separate duplicate conversion endpoint unless needed for a guided return flow.

7. `commerce/templates/commerce/quotation_detail.html`
   - Keep/label Convert action and optional print/share/skip behavior.

8. `commerce/templates/commerce/add_order_smooth.html`
   - Show source quotation context and editable copied items.
   - Add clear save/print/share/skip controls only in Batch B scope.

9. `commerce/forms.py`
   - Add validation or formset support only where the existing order edit path uses forms.

10. `commerce/tests_...` or focused test module
    - Add isolated quotation/order conversion tests.

11. `accounts/templates/accounts/dashboard.html`
    - No redesign; retain navigation and add only an existing-screen guided link if needed.

## Proposed additive migration

Candidate migration operations:

- Add `converted_at` and `converted_by` where desired.
- Add unique partial constraint or one-to-one relation for `Order.quotation`.
- Add source quotation item snapshot fields to `OrderItem`.
- Optionally change `OrderItem.qty` to decimal.

Before constraint creation, run a read-only duplicate report. Do not delete or merge existing duplicate conversion rows.

## Tenant security strategy

- Centralize checks in the conversion service.
- Lock quotation and existing converted order.
- Validate party, products and warehouse before order creation.
- Use owner-filtered related managers.
- Add model `clean()` validation for quotation-linked order party/owner consistency.
- Ensure all service and UI entry points use the same rules.

## Isolated testing strategy

Use `khatapro.test_settings.py` with a unique `BILLENTRA_TEST_RUN_ID`.
Use synthetic users with unique email addresses and no production records.

Minimum tests:

1. Approved quotation converts successfully.
2. Every line item copies product, quantity, rate, tax, discount and warehouse.
3. Order items are independent from quotation items.
4. Editing order items leaves quote items unchanged.
5. Repeated conversion returns the original order.
6. Cross-tenant quote/party/product/warehouse conversion is rejected.
7. Draft, sent, verified, rejected and expired quotation states are rejected where intended.
8. Cancelled quotation handling is explicitly defined.
9. Decimal quantities are not truncated.
10. Order totals match corrected copy-and-edit rules.
11. Standalone order creation remains successful.
12. Quotation create/edit/print behavior remains successful.
13. Permission and plan checks block unauthorized users.
14. Conversion failure rolls back order, items, quote status and audit writes.
15. Concurrent conversion creates only one order.

## Risks and backward compatibility

- Changing `OrderItem.qty` is the largest migration risk because existing views, APIs and reports assume integer quantity.
- A uniqueness constraint may fail if active historical data contains duplicate quotation links.
- A snapshot field migration is additive but requires form/API serialization review.
- Replacing direct view conversion could alter standalone order behavior if branches are not separated.
- Print/share behavior must remain optional and must not trigger invoice or payment creation.
- Existing admin conversion bypasses UI; both paths must share the service.

## Explicit files that must not be changed in Batch B implementation

- Invoice/payment models or workflows
- Ledger posting and reversal foundation files
- `orders/` application
- `billing/` application
- Historical migrations
- Active `db.sqlite3`
- Stock and financial records
- Procurement workflow files unless directly required for shared commerce quantity validation
- Print/share/skip implementations in later invoice/payment batches
