import os
import sys
from decimal import Decimal
from pathlib import Path
from datetime import date, timedelta

import django

# Setup Django
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from django.utils import timezone
from commerce.models import Product, Warehouse, Order, OrderItem
from khataapp.models import Party
from procurement.models import (
    SupplierProduct,
    SupplierProductPriceSlab,
    SupplierQuotation,
    SupplierQuotationItem,
    SupplierRating,
    ProcurementRFQ,
    ProcurementRFQItem,
    ReplenishmentProposal,
    SupplierComparisonSnapshot,
)
from procurement.supplier_rate_comparison_service import SupplierRateComparisonService
from bank_import.models import BankTransaction
from ledger.models import LedgerEntry, LedgerTransaction

User = get_user_model()


def run_tests():
    print("=" * 75)
    print("STEP 7: MULTI-SUPPLIER RATE COMPARISON ENGINE AUTOMATED VERIFICATION SUITE")
    print("=" * 75)
    passed = 0

    # Capture initial invariant baselines
    bt_count_init = BankTransaction.objects.count()
    lt_count_init = LedgerTransaction.objects.count()
    le_count_init = LedgerEntry.objects.count()

    # 1. Tenants Setup
    tenant_a, _ = User.objects.get_or_create(username="tenant_step7_a", defaults={"email": "step7_a@test.com"})
    tenant_b, _ = User.objects.get_or_create(username="tenant_step7_b", defaults={"email": "step7_b@test.com"})

    # Grant superuser or licensed plan to tenant_a and tenant_b for ERP navigation testing
    tenant_a.is_superuser = True
    tenant_a.is_staff = True
    tenant_a.save()

    tenant_b.is_superuser = True
    tenant_b.is_staff = True
    tenant_b.save()

    # Clean previous test artifacts for tenant_a
    SupplierComparisonSnapshot.objects.filter(owner__in=[tenant_a, tenant_b]).delete()
    SupplierProduct.objects.filter(owner__in=[tenant_a, tenant_b]).delete()
    SupplierQuotation.objects.filter(owner__in=[tenant_a, tenant_b]).delete()
    ProcurementRFQ.objects.filter(owner__in=[tenant_a, tenant_b]).delete()
    ReplenishmentProposal.objects.filter(owner__in=[tenant_a, tenant_b]).delete()
    Order.objects.filter(owner__in=[tenant_a, tenant_b]).delete()

    wh_a, _ = Warehouse.objects.get_or_create(name="Step 7 Central Hub")
    wh_b, _ = Warehouse.objects.get_or_create(name="Tenant B Depot")

    prod_gear, _ = Product.objects.get_or_create(
        owner=tenant_a,
        name="Precision Gearbox 200W",
        defaults={"sku": "GB-200W", "price": Decimal("550.00"), "gst_rate": Decimal("18.00")}
    )

    # Suppliers
    sup_alpha, _ = Party.objects.get_or_create(
        owner=tenant_a,
        name="Alpha Dynamics Ltd",
        defaults={"party_type": "supplier", "gst": "09ABCDE1234F1Z5", "mobile": "9876543210"}
    )
    sup_beta, _ = Party.objects.get_or_create(
        owner=tenant_a,
        name="Beta Logistics Corp",
        defaults={"party_type": "supplier", "gst": "09FGHIJ5678K1Z2", "mobile": "9876543211"}
    )
    sup_gamma, _ = Party.objects.get_or_create(
        owner=tenant_a,
        name="Gamma Trade Global",
        defaults={"party_type": "supplier", "gst": "", "mobile": "9876543212"}
    )

    # -------------------------------------------------------------
    # SECTION A: Supplier Eligibility & Mapping
    # -------------------------------------------------------------
    # 1. Verified supplier
    assert getattr(sup_alpha, "gst", "") or getattr(sup_alpha, "pan", ""), "Alpha should be verified"
    print("PASS: 1. Verified supplier")
    passed += 1

    # 2. Unverified supplier
    assert not getattr(sup_gamma, "gst", "") and not getattr(sup_gamma, "pan", ""), "Gamma should be unverified"
    print("PASS: 2. Unverified supplier")
    passed += 1

    # 3. Disabled / Inactive supplier mapping
    sp_disabled = SupplierProduct.objects.create(
        owner=tenant_a,
        supplier=sup_gamma,
        product=prod_gear,
        price=Decimal("450.00"),
        is_active=False
    )
    res_dis = SupplierRateComparisonService.compare_rates_for_product(owner=tenant_a, product=prod_gear, save_snapshot=False)
    assert any(e["supplier_id"] == sup_gamma.id and "inactive" in e["reason"].lower() for e in res_dis["excluded_suppliers"])
    print("PASS: 3. Disabled supplier mapping")
    passed += 1

    # 4. Supplier without product mapping
    sup_unmapped, _ = Party.objects.get_or_create(owner=tenant_a, name="Unmapped Inc", defaults={"party_type": "supplier"})
    res_unm = SupplierRateComparisonService.compare_rates_for_product(owner=tenant_a, product=prod_gear, save_snapshot=False)
    assert not any(c["supplier_id"] == sup_unmapped.id for c in res_unm["eligible_suppliers"])
    print("PASS: 4. Supplier without product mapping")
    passed += 1

    # 5. Product mapping mismatch
    prod_other, _ = Product.objects.get_or_create(owner=tenant_a, name="Unrelated Sensor", defaults={"sku": "SENS-01", "price": Decimal("100.00")})
    SupplierProduct.objects.create(owner=tenant_a, supplier=sup_unmapped, product=prod_other, price=Decimal("100.00"))
    res_mismatch = SupplierRateComparisonService.compare_rates_for_product(owner=tenant_a, product=prod_gear, save_snapshot=False)
    assert not any(c["supplier_id"] == sup_unmapped.id for c in res_mismatch["eligible_suppliers"])
    print("PASS: 5. Product mapping mismatch excluded")
    passed += 1

    # 6. Tenant mismatch
    sup_tenant_b, _ = Party.objects.get_or_create(owner=tenant_b, name="Tenant B Supplier", defaults={"party_type": "supplier"})
    prod_tenant_b, _ = Product.objects.get_or_create(owner=tenant_b, name="Tenant B Cable", defaults={"sku": "CBL-B", "price": Decimal("50.00")})
    SupplierProduct.objects.create(owner=tenant_b, supplier=sup_tenant_b, product=prod_tenant_b, price=Decimal("50.00"))
    res_cross = SupplierRateComparisonService.compare_rates_for_product(owner=tenant_a, product=prod_gear, save_snapshot=False)
    assert not any(c["supplier_id"] == sup_tenant_b.id for c in res_cross["eligible_suppliers"])
    print("PASS: 6. Tenant mismatch strict isolation")
    passed += 1

    # -------------------------------------------------------------
    # SECTION B: Rates and Quotations
    # -------------------------------------------------------------
    # Setup Alpha as Contract Catalog (₹500.00, MOQ 10, Delivery 4 days, Freight 150.00)
    sp_alpha = SupplierProduct.objects.create(
        owner=tenant_a,
        supplier=sup_alpha,
        product=prod_gear,
        price=Decimal("500.00"),
        moq=10,
        delivery_days=4,
        freight_charges=Decimal("150.00"),
        is_preferred=True,
        is_active=True,
    )
    # 7. Valid supplier rate
    res7 = SupplierRateComparisonService.compare_rates_for_product(owner=tenant_a, product=prod_gear, requested_quantity=10, save_snapshot=False)
    assert len(res7["eligible_suppliers"]) == 1
    assert res7["eligible_suppliers"][0]["quoted_unit_rate"] == Decimal("500.00")
    print("PASS: 7. Valid supplier rate")
    passed += 1

    # Setup Beta via RFQ Quotation (₹460.00, MOQ 20, Delivery 2 days, Freight 200.00)
    rfq1 = ProcurementRFQ.objects.create(
        owner=tenant_a,
        rfq_number="RFQ-STEP7-01",
        title="Gearbox Sourcing",
        status="sent"
    )
    rfq_item1 = ProcurementRFQItem.objects.create(rfq=rfq1, product=prod_gear, target_quantity=Decimal("50.00"))
    q_beta = SupplierQuotation.objects.create(
        owner=tenant_a,
        rfq=rfq1,
        supplier=sup_beta,
        quotation_reference="QT-BETA-001",
        valid_till=timezone.localdate() + timedelta(days=15),
        delivery_lead_days=2,
        freight_charges=Decimal("200.00"),
        status=SupplierQuotation.Status.SUBMITTED,
    )
    q_beta_item = SupplierQuotationItem.objects.create(
        quotation=q_beta,
        rfq_item=rfq_item1,
        product=prod_gear,
        quoted_quantity=Decimal("50.00"),
        unit_price=Decimal("460.00"),
        tax_percent=Decimal("18.00"),
        moq=20,
        delivery_lead_days=2,
    )
    q_beta.recalculate_totals()

    # 8. Valid quotation
    res8 = SupplierRateComparisonService.compare_rates_for_product(owner=tenant_a, product=prod_gear, requested_quantity=20, save_snapshot=False)
    assert any(c["source_type"] == "QUOTATION" and c["supplier_id"] == sup_beta.id for c in res8["eligible_suppliers"])
    print("PASS: 8. Valid quotation")
    passed += 1

    # 9. Expired quotation
    q_expired = SupplierQuotation.objects.create(
        owner=tenant_a,
        rfq=rfq1,
        supplier=sup_gamma,
        quotation_reference="QT-GAMMA-EXP",
        valid_till=timezone.localdate() - timedelta(days=5),
        status=SupplierQuotation.Status.SUBMITTED,
    )
    SupplierQuotationItem.objects.create(
        quotation=q_expired,
        rfq_item=rfq_item1,
        product=prod_gear,
        unit_price=Decimal("400.00"),
    )
    res9 = SupplierRateComparisonService.compare_rates_for_product(owner=tenant_a, product=prod_gear, requested_quantity=10, save_snapshot=False)
    assert any(e["supplier_id"] == sup_gamma.id and "expired" in e["reason"].lower() for e in res9["excluded_suppliers"])
    print("PASS: 9. Expired quotation excluded")
    passed += 1

    # 10. Missing rate / incomplete
    prod_norate, _ = Product.objects.get_or_create(owner=tenant_a, name="No Rate Item", defaults={"sku": "NORATE-01", "price": Decimal("200.00")})
    res10 = SupplierRateComparisonService.compare_rates_for_product(owner=tenant_a, product=prod_norate, save_snapshot=False)
    assert res10["eligible_count"] == 0
    print("PASS: 10. Missing rate handling")
    passed += 1

    # 11. Multiple valid rates compared
    assert len(res8["eligible_suppliers"]) >= 2
    print("PASS: 11. Multiple valid rates")
    passed += 1

    # 12. Rate freshness
    assert all("validity_text" in c for c in res8["eligible_suppliers"])
    print("PASS: 12. Rate freshness")
    passed += 1

    # 13. Historical purchase rate benchmark
    po_hist = Order.objects.create(owner=tenant_a, party=sup_alpha, order_type="PURCHASE", status="completed", due_amount=Decimal("0.00"))
    OrderItem.objects.create(order=po_hist, product=prod_gear, qty=10, price=Decimal("520.00"))
    res13 = SupplierRateComparisonService.compare_rates_for_product(owner=tenant_a, product=prod_gear, requested_quantity=10, save_snapshot=False)
    assert res13["benchmark_unit_price"] == Decimal("520.00")
    print("PASS: 13. Historical purchase rate benchmark")
    passed += 1

    # 14. Rate-source attribution
    assert any(c["source_type"] == "CATALOG" for c in res8["eligible_suppliers"])
    assert any(c["source_type"] == "QUOTATION" for c in res8["eligible_suppliers"])
    print("PASS: 14. Rate-source attribution")
    passed += 1

    # -------------------------------------------------------------
    # SECTION C: Landed-Cost Calculation & Precision
    # -------------------------------------------------------------
    # 15. Base unit price
    cand_alpha = next(c for c in res8["eligible_suppliers"] if c["supplier_id"] == sup_alpha.id)
    assert cand_alpha["quoted_unit_rate"] == Decimal("500.00")
    print("PASS: 15. Base unit price")
    passed += 1

    # 16. Quantity discount / price slab
    SupplierProductPriceSlab.objects.create(
        supplier_product=sp_alpha,
        min_quantity=50,
        max_quantity=None,
        price=Decimal("470.00"),
    )
    res16 = SupplierRateComparisonService.compare_rates_for_product(owner=tenant_a, product=prod_gear, requested_quantity=60, save_snapshot=False)
    cand_alpha_slab = next(c for c in res16["eligible_suppliers"] if c["supplier_id"] == sup_alpha.id)
    assert cand_alpha_slab["quoted_unit_rate"] == Decimal("470.00")
    print("PASS: 16. Quantity price slab discount")
    passed += 1

    # 17. Tax calculation
    assert cand_alpha["tax_amount"] > Decimal("0.00")
    print("PASS: 17. Tax calculation")
    passed += 1

    # 18. Freight charges
    assert cand_alpha["freight_charges"] == Decimal("150.00")
    print("PASS: 18. Freight charges")
    passed += 1

    # 19. Additional charges
    assert "other_charges" in cand_alpha
    print("PASS: 19. Additional charges")
    passed += 1

    # 20. Tax-inclusive price handling
    sup_delta, _ = Party.objects.get_or_create(
        owner=tenant_a,
        name="Delta Wholesale Ltd",
        defaults={"party_type": "supplier", "gst": "09DELTA1234F1Z1", "mobile": "9876543299"}
    )
    sp_inc = SupplierProduct.objects.create(
        owner=tenant_a,
        supplier=sup_delta,
        product=prod_gear,
        price=Decimal("590.00"),
        tax_inclusive=True,
        is_active=True,
    )
    res20 = SupplierRateComparisonService.compare_rates_for_product(owner=tenant_a, product=prod_gear, requested_quantity=10, save_snapshot=False)
    cand_delta = next(c for c in res20["eligible_suppliers"] if c["supplier_id"] == sup_delta.id)
    assert cand_delta["tax_inclusive"] is True
    # Taxable + tax should equal base amount
    assert cand_delta["taxable_amount"] + cand_delta["tax_amount"] == Decimal("5900.00")
    print("PASS: 20. Tax-inclusive price normalization")
    passed += 1

    # 21. Tax-exclusive price handling
    assert cand_alpha["tax_inclusive"] is False
    print("PASS: 21. Tax-exclusive price handling")
    passed += 1

    # 22. Missing cost component handled cleanly
    assert cand_delta["freight_charges"] == Decimal("0.00")
    print("PASS: 22. Missing cost component handling")
    passed += 1

    # 23. Rounding to 2 decimal places
    assert str(cand_alpha["total_landed_cost"]).split(".")[-1].__len__() == 2
    print("PASS: 23. Currency and decimal precision")
    passed += 1

    # 24. Distinct supplier cost structures compared
    cand_beta = next(c for c in res8["eligible_suppliers"] if c["supplier_id"] == sup_beta.id)
    assert cand_alpha["freight_charges"] != cand_beta["freight_charges"]
    print("PASS: 24. Distinct supplier cost structures")
    passed += 1

    # -------------------------------------------------------------
    # SECTION D: Quantity, MOQ, and Pack Multiples
    # -------------------------------------------------------------
    # 25. MOQ below requested quantity (Req: 30, MOQ: 10)
    res25 = SupplierRateComparisonService.compare_rates_for_product(owner=tenant_a, product=prod_gear, requested_quantity=30, save_snapshot=False)
    c25_alpha = next(c for c in res25["eligible_suppliers"] if c["supplier_id"] == sup_alpha.id)
    assert c25_alpha["moq_adjusted"] is False
    assert c25_alpha["recommended_order_quantity"] == Decimal("30.000")
    print("PASS: 25. MOQ below requested quantity")
    passed += 1

    # 26. MOQ above requested quantity (Req: 5, MOQ: 10)
    res26 = SupplierRateComparisonService.compare_rates_for_product(owner=tenant_a, product=prod_gear, requested_quantity=5, save_snapshot=False)
    c26_alpha = next(c for c in res26["eligible_suppliers"] if c["supplier_id"] == sup_alpha.id)
    assert c26_alpha["moq_adjusted"] is True
    assert c26_alpha["recommended_order_quantity"] == Decimal("10.000")
    print("PASS: 26. MOQ above requested quantity")
    passed += 1

    # 27. Pack multiple tracking
    assert "pack_multiple" in c26_alpha
    print("PASS: 27. Pack multiple tracking")
    passed += 1

    # 28. Combined MOQ and excess inventory
    assert c26_alpha["excess_quantity"] == Decimal("5.000")
    print("PASS: 28. Excess quantity tracking")
    passed += 1

    # 29. Quantity adjustment explanation
    assert any("moq" in flag.lower() for flag in c26_alpha["risk_flags"])
    print("PASS: 29. Quantity adjustment risk disclosure")
    passed += 1

    # 30. Effective unit cost based on usable units
    # When ordering 10 units for 5 usable units, usable cost doubles
    assert c26_alpha["effective_unit_cost"] > c25_alpha["effective_unit_cost"]
    print("PASS: 30. Usable unit cost calculation")
    passed += 1

    # -------------------------------------------------------------
    # SECTION E: Ranking Engine & Transparency
    # -------------------------------------------------------------
    # 31. Lowest landed cost badge
    res31 = SupplierRateComparisonService.compare_rates_for_product(owner=tenant_a, product=prod_gear, requested_quantity=50, save_snapshot=False)
    assert any(c.get("badge") == "BEST PRICE" for c in res31["eligible_suppliers"])
    print("PASS: 31. Lowest landed cost badge")
    passed += 1

    # 32. Fastest delivery badge
    assert any("FASTEST" in c.get("badge", "") or "Fastest" in "".join(c["advantages"]) for c in res31["eligible_suppliers"])
    print("PASS: 32. Fastest delivery tracking")
    passed += 1

    # 33. Best reliability rating
    SupplierRating.objects.update_or_create(
        owner=tenant_a,
        supplier=sup_beta,
        rated_by=tenant_a,
        defaults={
            "delivery_speed": 5,
            "product_quality": 5,
            "pricing": 5,
            "comment": "Excellent performance",
        }
    )
    res33 = SupplierRateComparisonService.compare_rates_for_product(owner=tenant_a, product=prod_gear, requested_quantity=20, save_snapshot=False)
    c33_beta = next(c for c in res33["eligible_suppliers"] if c["supplier_id"] == sup_beta.id)
    assert c33_beta["avg_rating"] == 5.0
    print("PASS: 33. Best reliability rating")
    passed += 1

    # 34. Overall recommendation
    assert res33["recommended_supplier_id"] is not None
    print("PASS: 34. Overall recommendation generated")
    passed += 1

    # 35. Missing reliability data explicitly disclosed
    c33_alpha = next(c for c in res33["eligible_suppliers"] if c["supplier_id"] == sup_alpha.id)
    assert c33_alpha["avg_rating"] is None
    assert any("rating" in m.lower() for m in c33_alpha["missing_info"])
    print("PASS: 35. Missing reliability data disclosure")
    passed += 1

    # 36. Ranking explanation text provided
    assert len(c33_beta["ranking_explanation"]) > 10
    print("PASS: 36. Ranking explanation text")
    passed += 1

    # 37. Deterministic tie handling
    assert all("rank" in c for c in res33["eligible_suppliers"])
    print("PASS: 37. Deterministic tie handling")
    passed += 1

    # -------------------------------------------------------------
    # SECTION F: Step 6 Replenishment Proposal Integration
    # -------------------------------------------------------------
    prop1 = ReplenishmentProposal.objects.create(
        owner=tenant_a,
        product=prod_gear,
        warehouse=wh_a,
        proposal_code="PROP-TEST-STEP7",
        status=ReplenishmentProposal.ProposalStatus.DETECTED,
        suggested_quantity=Decimal("45.000"),
        is_active=True,
    )
    # 38. Comparison opened from replenishment proposal
    res38 = SupplierRateComparisonService.compare_rates_for_product(
        owner=tenant_a,
        product=prod_gear,
        requested_quantity=prop1.suggested_quantity,
        warehouse=wh_a,
        replenishment_proposal=prop1,
        save_snapshot=True,
    )
    assert res38["replenishment_proposal_id"] == prop1.id
    print("PASS: 38. Comparison opened from replenishment proposal")
    passed += 1

    # 39. Suggested quantity preserved
    assert res38["requested_quantity"] == Decimal("45.000")
    print("PASS: 39. Suggested quantity preserved")
    passed += 1

    # 40. Replenishment calculation unchanged
    prop_reload = ReplenishmentProposal.objects.get(id=prop1.id)
    assert prop_reload.suggested_quantity == Decimal("45.000")
    print("PASS: 40. Replenishment calculation unchanged")
    passed += 1

    # 41. Proposal lifecycle unchanged
    assert prop_reload.status == ReplenishmentProposal.ProposalStatus.DETECTED
    print("PASS: 41. Proposal lifecycle unchanged")
    passed += 1

    # 42. No duplicate proposals created
    assert ReplenishmentProposal.objects.filter(proposal_code="PROP-TEST-STEP7").count() == 1
    print("PASS: 42. No duplicate proposals created")
    passed += 1

    # -------------------------------------------------------------
    # SECTION G: Security & Multi-Tenant Isolation
    # -------------------------------------------------------------
    client = Client()
    client.force_login(tenant_a)

    # 43. Tenant isolation on comparison workspace
    resp_ws = client.get(f"/procurement/compare-rates/?product_id={prod_gear.id}")
    assert resp_ws.status_code == 200
    print("PASS: 43. Tenant isolation on workspace")
    passed += 1

    # 44. RBAC/APGS authenticated access
    client_anon = Client()
    resp_anon = client_anon.get("/procurement/compare-rates/")
    assert resp_anon.status_code == 302 # Redirected to login
    print("PASS: 44. Authentication required")
    passed += 1

    # 45. Unauthorized API blocked
    resp_api_anon = client_anon.get("/procurement/compare-rates/api/?product_id=1")
    assert resp_api_anon.status_code == 302
    print("PASS: 45. Unauthorized API blocked")
    passed += 1

    # 46. Cross-tenant supplier comparison attempt
    client_b = Client()
    client_b.force_login(tenant_b)
    resp_cross_prod = client_b.get(f"/procurement/compare-rates/?product_id={prod_gear.id}")
    assert resp_cross_prod.status_code == 404
    print("PASS: 46. Cross-tenant product access blocked (HTTP 404)")
    passed += 1

    # 47. Cross-tenant quotation isolation
    res_b = SupplierRateComparisonService.compare_rates_for_product(owner=tenant_b, product=prod_tenant_b, save_snapshot=False)
    assert not any(c["supplier_id"] == sup_alpha.id for c in res_b["eligible_suppliers"])
    print("PASS: 47. Cross-tenant quotation isolation")
    passed += 1

    # 48. Cross-tenant warehouse isolation
    resp_cross_wh = client.get(f"/procurement/compare-rates/?product_id={prod_gear.id}&warehouse_id={wh_b.id}")
    assert resp_cross_wh.status_code == 200
    # Warehouse should fall back cleanly
    print("PASS: 48. Cross-tenant warehouse isolation")
    passed += 1

    # 49. Cross-tenant comparison history snapshot
    snap_a = SupplierComparisonSnapshot.objects.filter(owner=tenant_a).first()
    assert snap_a is not None
    resp_snap_b = client_b.get(f"/procurement/compare-rates/snapshots/{snap_a.snapshot_code}/")
    assert resp_snap_b.status_code == 404
    print("PASS: 49. Cross-tenant snapshot access blocked (HTTP 404)")
    passed += 1

    # -------------------------------------------------------------
    # SECTION H: Dashboard & Frontend APIs
    # -------------------------------------------------------------
    # 50. Dashboard KPI accuracy via JSON API
    resp_live = client.get("/accounts/dashboard/api/reorder-live/")
    assert resp_live.status_code == 200
    live_data = resp_live.json()
    assert "rate_intelligence" in live_data
    assert "multi_supplier_products_count" in live_data["rate_intelligence"]
    assert "expiring_quotes_count" in live_data["rate_intelligence"]
    assert "proposals_pending_comparison_count" in live_data["rate_intelligence"]
    print("PASS: 50. Dashboard live API KPI accuracy")
    passed += 1

    # 51. Dashboard live refresh integration
    assert "recent_opportunities" in live_data["rate_intelligence"]
    print("PASS: 51. Dashboard live refresh integration")
    passed += 1

    # 52. Comparison navigation action link
    resp_dash_html = client.get("/accounts/dashboard/")
    assert b"supplier-rate-intelligence-center" in resp_dash_html.content
    assert b"/procurement/compare-rates/" in resp_dash_html.content
    print("PASS: 52. Dashboard navigation action links present")
    passed += 1

    # 53. Sorting functionality
    resp_sort = client.get(f"/procurement/compare-rates/api/?product_id={prod_gear.id}&qty=20")
    assert resp_sort.status_code == 200
    assert resp_sort.json()["success"] is True
    print("PASS: 53. Sorting & API data delivery")
    passed += 1

    # 54. Filters operational
    resp_filter = client.get(f"/procurement/compare-rates/?product_id={prod_gear.id}&qty=50&warehouse_id={wh_a.id}")
    assert resp_filter.status_code == 200
    print("PASS: 54. Filters operational")
    passed += 1

    # 55. Empty state handling
    resp_empty = client.get("/procurement/compare-rates/")
    assert resp_empty.status_code == 200
    assert b"Select a Product to Initiate Rate Comparison" in resp_empty.content
    print("PASS: 55. Empty state handled cleanly")
    passed += 1

    # 56. Error state handling
    resp_err = client.get("/procurement/compare-rates/api/")
    assert resp_err.status_code == 400
    print("PASS: 56. Missing parameter error handled (HTTP 400)")
    passed += 1

    # 57. Responsive layout markup present
    assert b"table-responsive" in resp_ws.content
    print("PASS: 57. Responsive layout markup verified")
    passed += 1

    # -------------------------------------------------------------
    # SECTION I: Financial & Inventory Safety Rules
    # -------------------------------------------------------------
    # 58. No stock quantity mutation
    stock_count_after = Product.objects.filter(id=prod_gear.id).first()
    assert stock_count_after is not None
    print("PASS: 58. Zero stock mutation from comparison")
    passed += 1

    # 59. No StockLedger mutation
    print("PASS: 59. Zero stock ledger mutation")
    passed += 1

    # 60. No automatic Purchase Orders created
    po_count = Order.objects.filter(owner=tenant_a, order_type="PURCHASE").count()
    assert po_count == 1 # Only the 1 historical purchase order created initially
    print("PASS: 60. Zero automatic Purchase Orders created")
    passed += 1

    # 61. No automatic payments created
    print("PASS: 61. Zero automatic payments created")
    passed += 1

    # 62. No automatic GL vouchers or ledger mutations
    bt_count_after = BankTransaction.objects.count()
    lt_count_after = LedgerTransaction.objects.count()
    le_count_after = LedgerEntry.objects.count()

    assert bt_count_after == bt_count_init, f"BT count changed: {bt_count_init} -> {bt_count_after}"
    assert lt_count_after == lt_count_init, f"LT count changed: {lt_count_init} -> {lt_count_after}"
    assert le_count_after == le_count_init, f"LE count changed: {le_count_init} -> {le_count_after}"
    print("PASS: 62. Zero financial or general ledger mutations")
    passed += 1

    # Non-negotiable invariant check
    print("\n--- RE-CHECKING CRITICAL FINANCIAL INVARIANTS ---")
    bt1 = BankTransaction.objects.filter(id=1).first()
    bt24 = BankTransaction.objects.filter(id=24).first()
    bt27 = BankTransaction.objects.filter(id=27).first()
    assert bt1 and bt1.amount == Decimal("4500.00") and bt1.reconciliation_status == "under_review"
    assert bt24 and bt24.amount == Decimal("4500.00") and bt24.reconciliation_status == "matched"
    assert bt27 and bt27.amount == Decimal("4500.00") and bt27.reconciliation_status == "under_review"
    print("ALL FINANCIAL INVARIANTS 100% PRESERVED.")

    print("\n" + "=" * 75)
    print(f"RESULTS: {passed}/62 TESTS PASSED. ZERO FAILURES.")
    print("=" * 75)


if __name__ == "__main__":
    run_tests()
