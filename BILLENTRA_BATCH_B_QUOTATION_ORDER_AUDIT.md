# BILLENTRA Batch B — Quotation to Order Audit

**Status:** AUDITED / READY FOR APPROVAL

## Scope

Read-only audit only. No application code, models, migrations, templates, JavaScript, CSS, tests or financial records were modified.

## Executive conclusion

A usable quotation-to-order flow already exists in two places:

1. An interactive user flow: quotation detail/list redirects to `commerce:add_order`, which prefills quotation data and creates the order during an atomic POST.
2. An admin/service flow: `convert_quotation_to_order_now()` immediately creates an order and order items, marks the quotation converted, and writes an audit log.

The flow is close to the intended direction but is not complete as a guided, auditable, database-safe conversion foundation. The main implementation gaps are decimal quantity loss, no database-level one-order-per-quotation guarantee, weak service-level actor/tenant validation, partial snapshot data loss, global warehouse tenancy ambiguity, and missing explicit print/share/skip and permission behavior.

## Architecture and models

```text
Party owner
  |
  v
Quotation --1:N--> QuotationItem --> Product
  |                       |
  |                       +--> Warehouse (no owner field)
  |
  +-- optional FK --> converted_order

Quotation + converted order:
Quotation.converted_order -> Order.quotation (reverse: Order.quotation)

Order --> Party
  |
  +--N:1--> owner
  +--N:1--> warehouse
  +--1:N--> OrderItem --> Product
```

Primary source:

- [Commerce quotation and order models](/C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem/commerce/models.py:191)
- [Quotation model](/C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem/commerce/models.py:452)
- [QuotationItem model](/C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem/commerce/models.py:537)
- [QuotationAuditLog model](/C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem/commerce/models.py:565)
- [Order source quotation field](/C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem/commerce/models.py:251)
- [Order totals and item totals](/C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem/commerce/models.py:336)

## Existing conversion behavior

### Interactive UI flow

`quotation_action(..., "convert")` requires approved status and non-expired validity, then redirects to the sales order creation URL with `quotation_id`.

Sources:

- [Quotation action conversion redirect](/C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem/commerce/views.py:891)
- [Conversion routes](/C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem/commerce/urls.py:57)
- [Quotation detail convert button](/C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem/commerce/templates/commerce/quotation_detail.html:58)

On GET, `add_order`:

- Reloads the quotation only if `party__owner=request.user`.
- Requires approved status.
- Rejects expired quotations.
- Rejects quotations where `converted_order_id` is already set.
- Prefills party, warehouse, date, first-line GST, notes and line products/rates/discounts/quantities.

Source: [Interactive prefill](/C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem/commerce/views.py:1813)

On POST:

- Locks the quotation with `select_for_update()`.
- Rejects non-approved, expired or already-converted quotations.
- Requires the party to remain unchanged.
- Creates `Order` with `owner=request.user`, `order_source="Quotation"`, and `quotation=locked_quotation`.
- Creates independently editable `OrderItem` rows.
- Updates the quotation status and `converted_order`, and adds `QuotationAuditLog`.
- Uses an outer `transaction.atomic()`.

Source: [Interactive conversion transaction](/C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem/commerce/views.py:1567)

### Admin/service flow

`convert_quotation_to_order_now()` locks the quotation and item rows, validates approved status, validity and existing conversion, derives owner from the party or created-by user, creates the order and copied items, changes the quotation status, sets `converted_order`, and writes audit evidence.

Sources:

- [Conversion service entry](/C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem/commerce/services/quotations.py:132)
- [Conversion validation](/C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem/commerce/services/quotations.py:84)
- [Line-copy helper](/C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem/commerce/services/quotations.py:105)
- [Admin conversion action](/C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem/commerce/admin.py:217)

## Audit against required behavior

| Requirement | Actual behavior | Result |
| --- | --- | --- |
| Convert approved quotation | UI and service require approved status | Present |
| Copy all eligible line items | UI and service iterate quotation items, but invalid/zero items are skipped | Partial |
| Preserve item IDs | Original quotation item IDs are not copied; independent order items receive new IDs | Gap |
| Preserve descriptions/raw names | No quotation description/raw name field is copied to `OrderItem.raw_name` | Gap |
| Preserve quantities | Quotation quantities are decimal, but order quantity is integer; UI and service convert/truncate to integer | Gap |
| Preserve units | Quotation and order items do not explicitly copy unit data | Gap |
| Preserve rates | Service and UI copy rates | Present |
| Preserve discounts | Quotation flat discount is copied as hidden flat discount in UI; service does not copy it directly to an order line field | Partial |
| Preserve taxes | UI uses first quote tax as order-wide GST; service copies each line tax, but OrderItem tax_percent plus Order tax_percent overlap | Partial |
| Preserve totals | Quotation totals are not copied as a fixed snapshot; order recalculates totals | Must be defined |
| Permanent source reference | `Quotation.converted_order` and `Order.quotation` preserve linkage | Present |
| Original quotation unchanged | Conversion changes status and converted-order FK as intended, but item records are not mutated | Item records safe; status/audit intentionally changes |
| Duplicate conversion | Runtime checks and row locking exist, but no database unique constraint on `Order.quotation` | Partial |
| Partial conversion | No partial conversion model or workflow | Not present |
| Status after conversion | Quotation becomes `converted` | Present |
| Cancelled/rejected/expired | Rejected and expired are blocked; quotation has no `cancelled` status | Rejected/expired blocked; cancelled state absent |
| Tenant ownership | UI filters by party owner and party/user; service derives owner without verifying the actor tenant | Partial |
| Concurrent conversion | Interactive POST locks the quotation and is atomic; direct service uses select-for-update; database-level duplicate guarantee is absent | Partial |
| Editing order independence | Order items are separate rows | Present |

## Identified gaps and root causes

1. **Quantity mismatch**
   - Quotation `qty` is `Decimal(14,2)`.
   - Order `qty` is `PositiveIntegerField`.
   - Interactive POST and service conversion use integer conversion or `int(...)`, so fractions are lost.

2. **No database idempotency**
   - `Order.quotation` is nullable `ForeignKey`, not unique or one-to-one.
   - Runtime checks are vulnerable to future/bypass paths and direct model creation.

3. **Two separate conversion implementations**
   - Interactive view creates a manually populated order.
   - Service/admin implementation immediately creates a copied order.
   - They do not share one canonical conversion contract, making behavior and validation drift possible.

4. **Weak service tenant/actor validation**
   - `convert_quotation_to_order_now()` accepts `performed_by` but does not verify it is the quotation/party owner.
   - Owner fallback is party owner or created-by.
   - Admin queryset could operate across owners.

5. **Warehouse tenancy**
   - `Warehouse` has no owner field in this model.
   - Conversion UI and creation paths accept a warehouse without explicitly proving tenant ownership.

6. **Snapshot incompleteness**
   - Quotation item snapshot exists only in `QuotationItem`.
   - Order item has no explicit source quotation item/reference or copied raw description/unit fields.
   - Product and rates can change independently after conversion.

7. **Discount/tax duplication**
   - `QuotationItem.discount` is treated inconsistently: UI prefill can become a line flat discount, while service ignores it in `OrderItem`.
   - Order has both order-wide tax totals and per-item tax percent.

8. **Missing guided step behavior**
   - Print and Share are not an enforced guided intermediate state.
   - Skip is not a defined workflow state.
   - There is no explicit post-save print/share/skip action in the conversion page.

9. **Incomplete permission enforcement**
   - Quotation create/detail/edit/action views use login checks but no consistent ERP action permission check.
   - `add_order` is login-protected only; plan gating is primarily dashboard-level.

10. **Potential print tenant mismatch**
   - Quotation detail is filtered by `party__owner=request.user`.
   - `quotation_print` is filtered by `created_by=request.user`, not party owner. This can differ for shared/sub-user workflows and needs security review.

## UI and navigation audit

- Quotation creation/edit: [quotation_create.html](/C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem/commerce/templates/commerce/quotation_create.html:26)
- Quotation detail and Convert button: [quotation_detail.html](/C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem/commerce/templates/commerce/quotation_detail.html:39)
- Quotation list and conversion action: [quotation_list_page.html](/C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem/commerce/templates/commerce/partials/quotation_list_page.html:20)
- Order creation: [add_order_smooth.html](/C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem/commerce/templates/commerce/add_order_smooth.html:49)
- Dashboard entry points: [dashboard quotation actions](/C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem/accounts/templates/accounts/dashboard.html:3778)
- Print: quotation detail and printable route exist.
- Share: no dedicated share action found.
- Skip: no skip state or confirmation found.
- Responsive behavior: responsive HTML and smart-page classes exist, but guided workflow behavior is not separately represented.

## Existing tests

No quotation-specific tests were found in `commerce/tests.py`.
One quotation PDF UAT test exists in [tests_remaining_8_pdf_uat.py](/C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem/commerce/tests_remaining_8_pdf_uat.py:55). It validates PDF rendering, not conversion integrity.

## Data integrity observations

- Quotation items are protected against product deletion with `PROTECT`.
- Order items are independently editable and are a separate set.
- Conversion is inside transactions in both user and service paths.
- Order save recalculates order totals after items are created.
- There is no direct stock movement or ledger posting in the audited conversion paths.
- No invoice or payment creation occurs during conversion.
- Existing invoice/voucher conversion later in the order flow is outside Batch B scope.

## Backward compatibility constraints

- Keep standalone order creation working.
- Keep existing manual order fields and sales/purchase behavior.
- Keep `Order.quotation` nullable for manual orders.
- Preserve existing quotation create/edit/print/list behavior.
- Preserve `orders` and `billing` domains unchanged.
- Do not alter existing historical quotes or orders.
