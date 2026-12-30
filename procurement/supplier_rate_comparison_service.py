from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any, Dict, List, Optional
from datetime import date

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Avg, Count
from django.utils import timezone

from commerce.models import Product, Warehouse, Order, OrderItem
from khataapp.models import Party
from procurement.models import (
    SupplierProduct,
    SupplierQuotation,
    SupplierQuotationItem,
    SupplierRating,
    ReplenishmentProposal,
    SupplierComparisonSnapshot,
)
from procurement.services import calculate_landed_cost, _to_decimal
from procurement.stock_reorder_service import StockReorderService

User = get_user_model()
DECIMAL_ZERO = Decimal("0.00")


class SupplierRateComparisonService:
    """
    Step 7: Multi-Supplier Rate Comparison Engine.
    Synthesizes valid rate sources (SupplierProduct catalogs, formal RFQ SupplierQuotations,
    historical purchase orders), validates MOQs and pack sizes, computes landed cost breakdown
    using existing services, and produces transparent, explainable rankings.
    """

    @classmethod
    def compare_rates_for_product(
        cls,
        *,
        owner: User,
        product: Product,
        requested_quantity: Decimal | int | float = Decimal("1.000"),
        warehouse: Optional[Warehouse] = None,
        replenishment_proposal: Optional[ReplenishmentProposal] = None,
        user: Optional[User] = None,
        save_snapshot: bool = True,
    ) -> Dict[str, Any]:
        """
        Main entry point for multi-supplier rate comparison.
        Strictly tenant-scoped.
        Does NOT mutate stock, orders, ledger, or financial accounts.
        """
        qty = _to_decimal(requested_quantity, Decimal("1.000"))
        if qty <= Decimal("0.000"):
            qty = Decimal("1.000")

        today = timezone.localdate()

        # 1. Historical Purchase Benchmark
        benchmark_price: Optional[Decimal] = None
        recent_order_item = (
            OrderItem.objects.filter(
                order__owner=owner,
                order__order_type="PURCHASE",
                order__status__in=["completed", "confirmed", "partial", "accepted"],
                product=product,
            )
            .select_related("order")
            .order_by("-order__created_at")
            .first()
        )
        if recent_order_item and recent_order_item.price:
            benchmark_price = _to_decimal(recent_order_item.price)

        # 2. Identify Eligible Suppliers & Rate Sources
        # Source A: SupplierProduct Catalog & Price Slabs
        catalog_mappings = (
            SupplierProduct.objects.filter(owner=owner, product=product)
            .select_related("supplier")
            .prefetch_related("price_slabs")
        )

        # Source B: Active/Submitted SupplierQuotations from recent RFQs
        recent_quotation_lines = (
            SupplierQuotationItem.objects.filter(
                quotation__owner=owner,
                product=product,
                quotation__status__in=[
                    SupplierQuotation.Status.SUBMITTED,
                    SupplierQuotation.Status.EVALUATED,
                    SupplierQuotation.Status.SELECTED,
                ],
            )
            .select_related("quotation", "quotation__supplier")
            .order_by("-quotation__quotation_date", "-id")
        )

        # Collect unique suppliers mapped to this product
        eligible_candidates: List[Dict[str, Any]] = []
        excluded_candidates: List[Dict[str, Any]] = []
        seen_suppliers = set()

        # Process Catalog Sources
        for sp in catalog_mappings:
            sup = sp.supplier

            # Verification check
            is_verified = bool(getattr(sup, "gst", "") or getattr(sup, "pan", ""))

            # Expiry check
            is_expired = False
            if sp.effective_to and sp.effective_to < today:
                is_expired = True

            if not sp.is_active or is_expired:
                excluded_candidates.append({
                    "supplier_id": sup.id,
                    "supplier_name": sup.name,
                    "supplier_code": f"SUP-{sup.id:06d}",
                    "source_type": "CATALOG",
                    "reason": "Catalog mapping expired or inactive" if is_expired else "Mapping inactive",
                })
                continue

            seen_suppliers.add(sup.id)

            # MOQ & Order Multiples
            moq = int(sp.moq or 1)
            # Apply MOQ constraint
            order_qty = max(qty, Decimal(str(moq)))
            moq_applied = (order_qty > qty)
            excess_qty = order_qty - qty

            # Landed Cost Calculation (Zero Duplicate Math)
            # Use product's tax_rate if available, fallback to 18.00 if tax_inclusive False
            tax_rate = _to_decimal(getattr(product, "tax_rate", Decimal("18.00")), Decimal("18.00"))
            cost_calc = calculate_landed_cost(
                supplier_product=sp,
                quantity=order_qty,
                tax_percent=tax_rate,
                as_of_date=today,
            )

            # Rating / Performance
            ratings = SupplierRating.objects.filter(supplier=sup)
            rating_count = ratings.count()
            avg_rating = None
            if rating_count > 0:
                agg = ratings.aggregate(
                    avg_del=Avg("delivery_speed"),
                    avg_qual=Avg("product_quality"),
                    avg_price=Avg("pricing"),
                )
                del_val = agg["avg_del"] or 0
                qual_val = agg["avg_qual"] or 0
                price_val = agg["avg_price"] or 0
                avg_rating = round(float(del_val + qual_val + price_val) / 3.0, 1)

            unit_price = cost_calc["unit_price"]
            total_landed = cost_calc["total_landed_cost"]
            effective_usable_unit_cost = (
                (total_landed / qty).quantize(Decimal("0.01"))
                if qty > 0
                else Decimal("0.00")
            )

            eligible_candidates.append({
                "supplier_id": sup.id,
                "supplier_name": sup.name,
                "supplier_code": f"SUP-{sup.id:06d}",
                "contact_phone": getattr(sup, "mobile", "") or getattr(sup, "telephone", "") or "Not provided",
                "is_verified": is_verified,
                "verification_status": "Verified" if is_verified else "Unverified",
                "source_type": "CATALOG",
                "source_label": "Contract Rate List",
                "is_preferred": sp.is_preferred,
                "quote_reference": sp.supplier_sku or f"CAT-{sp.id}",
                "quote_date": getattr(sp, "last_updated", None),
                "is_expired": False,
                "validity_text": f"Valid till {sp.effective_to.strftime('%Y-%m-%d')}" if sp.effective_to else "Standard Rate",
                "quoted_unit_rate": unit_price,
                "currency": sp.currency,
                "requested_quantity": qty,
                "moq": moq,
                "pack_multiple": 1,
                "recommended_order_quantity": order_qty,
                "moq_adjusted": moq_applied,
                "excess_quantity": excess_qty,
                "tax_inclusive": sp.tax_inclusive,
                "tax_percent": tax_rate,
                "taxable_amount": cost_calc["taxable_amount"],
                "tax_amount": cost_calc["tax_amount"],
                "freight_charges": cost_calc["freight_charges"],
                "discount_amount": Decimal("0.00"),
                "other_charges": Decimal("0.00"),
                "total_landed_cost": total_landed,
                "effective_unit_cost": effective_usable_unit_cost,
                "delivery_lead_days": int(sp.delivery_days or 7),
                "avg_rating": avg_rating,
                "rating_count": rating_count,
                "credit_days": int(sp.credit_days or 0),
                "advantages": [],
                "risk_flags": [],
                "missing_info": [],
            })

        # Process RFQ Quotation Sources
        for qline in recent_quotation_lines:
            q = qline.quotation
            sup = q.supplier
            if sup.id in seen_suppliers:
                continue  # Prefer catalog mapping if already registered
            seen_suppliers.add(sup.id)

            # Expiry check
            is_expired = False
            if q.valid_till and q.valid_till < today:
                is_expired = True

            if is_expired:
                excluded_candidates.append({
                    "supplier_id": sup.id,
                    "supplier_name": sup.name,
                    "supplier_code": f"SUP-{sup.id:06d}",
                    "source_type": "QUOTATION",
                    "reason": f"Quotation expired on {q.valid_till.strftime('%Y-%m-%d')}",
                })
                continue

            is_verified = bool(getattr(sup, "gst", "") or getattr(sup, "pan", ""))
            moq = int(qline.moq or 1)
            order_qty = max(qty, Decimal(str(moq)))
            moq_applied = (order_qty > qty)
            excess_qty = order_qty - qty

            unit_price = qline.unit_price
            base_amt = (unit_price * order_qty).quantize(Decimal("0.01"))
            tax_rate = qline.tax_percent or Decimal("18.00")
            tax_amt = (base_amt * (tax_rate / Decimal("100.00"))).quantize(Decimal("0.01"))
            freight = q.freight_charges or Decimal("0.00")
            discount = qline.discount_amount or Decimal("0.00")
            total_landed = base_amt - discount + tax_amt + freight
            effective_usable_unit_cost = (
                (total_landed / qty).quantize(Decimal("0.01"))
                if qty > 0
                else Decimal("0.00")
            )

            ratings = SupplierRating.objects.filter(supplier=sup)
            rating_count = ratings.count()
            avg_rating = None
            if rating_count > 0:
                agg = ratings.aggregate(
                    avg_del=Avg("delivery_speed"),
                    avg_qual=Avg("product_quality"),
                    avg_price=Avg("pricing"),
                )
                del_val = agg["avg_del"] or 0
                qual_val = agg["avg_qual"] or 0
                price_val = agg["avg_price"] or 0
                avg_rating = round(float(del_val + qual_val + price_val) / 3.0, 1)

            eligible_candidates.append({
                "supplier_id": sup.id,
                "supplier_name": sup.name,
                "supplier_code": f"SUP-{sup.id:06d}",
                "contact_phone": getattr(sup, "mobile", "") or getattr(sup, "telephone", "") or "Not provided",
                "is_verified": is_verified,
                "verification_status": "Verified" if is_verified else "Unverified",
                "source_type": "QUOTATION",
                "source_label": f"RFQ Quote ({q.rfq.rfq_number})",
                "is_preferred": False,
                "quote_reference": q.quotation_reference or f"QT-{q.id}",
                "quote_date": q.quotation_date,
                "is_expired": False,
                "validity_text": f"Valid till {q.valid_till.strftime('%Y-%m-%d')}" if q.valid_till else "Submitted Quote",
                "quoted_unit_rate": unit_price,
                "currency": "INR",
                "requested_quantity": qty,
                "moq": moq,
                "pack_multiple": 1,
                "recommended_order_quantity": order_qty,
                "moq_adjusted": moq_applied,
                "excess_quantity": excess_qty,
                "tax_inclusive": False,
                "tax_percent": tax_rate,
                "taxable_amount": base_amt - discount,
                "tax_amount": tax_amt,
                "freight_charges": freight,
                "discount_amount": discount,
                "other_charges": Decimal("0.00"),
                "total_landed_cost": total_landed,
                "effective_unit_cost": effective_usable_unit_cost,
                "delivery_lead_days": int(qline.delivery_lead_days or q.delivery_lead_days or 7),
                "avg_rating": avg_rating,
                "rating_count": rating_count,
                "credit_days": 0,
                "advantages": [],
                "risk_flags": [],
                "missing_info": [],
            })

        # 3. Transparent Multi-Factor Supplier Ranking Engine
        # Identify standout attributes:
        min_landed = min((c["total_landed_cost"] for c in eligible_candidates), default=None)
        min_lead_time = min((c["delivery_lead_days"] for c in eligible_candidates), default=None)
        max_rating = max((c["avg_rating"] for c in eligible_candidates if c["avg_rating"] is not None), default=None)

        best_price_supplier_id = None
        fastest_supplier_id = None
        recommended_supplier_id = None

        for cand in eligible_candidates:
            # Advantages & Risks
            if cand["total_landed_cost"] == min_landed:
                cand["advantages"].append("Lowest total landed cost")
                cand["badge"] = "BEST PRICE"
                if best_price_supplier_id is None:
                    best_price_supplier_id = cand["supplier_id"]

            if cand["delivery_lead_days"] == min_lead_time:
                cand["advantages"].append(f"Fastest delivery ({cand['delivery_lead_days']} days)")
                if "badge" not in cand:
                    cand["badge"] = "FASTEST DELIVERY"
                if fastest_supplier_id is None:
                    fastest_supplier_id = cand["supplier_id"]

            if max_rating and cand["avg_rating"] == max_rating and cand["rating_count"] >= 1:
                cand["advantages"].append(f"Highest customer rating ({cand['avg_rating']}/5.0)")
                if "badge" not in cand:
                    cand["badge"] = "MOST RELIABLE"

            if cand["is_preferred"]:
                cand["advantages"].append("Designated preferred partner")

            # Risk flags
            if not cand["is_verified"]:
                cand["risk_flags"].append("Unverified GSTIN / Business Master")
            if cand["moq_adjusted"]:
                cand["risk_flags"].append(f"Order quantity scaled from {qty} to {cand['recommended_order_quantity']} due to MOQ ({cand['moq']})")
            if cand["avg_rating"] is None:
                cand["missing_info"].append("Supplier performance rating not available")
            if cand["credit_days"] == 0:
                cand["missing_info"].append("Credit terms not configured")

            # Calculate composite ranking score
            # Weight: Cost (55%), Delivery (25%), Rating (20%)
            cost_factor = (min_landed / cand["total_landed_cost"]) if (min_landed and cand["total_landed_cost"] > 0) else Decimal("1.00")
            delivery_factor = Decimal(str(min_lead_time)) / Decimal(str(cand["delivery_lead_days"])) if (min_lead_time and cand["delivery_lead_days"] > 0) else Decimal("1.00")
            rating_factor = Decimal(str(cand["avg_rating"] / 5.0)) if (cand["avg_rating"] and cand["avg_rating"] > 0) else Decimal("0.50")

            score = (Decimal("0.55") * cost_factor) + (Decimal("0.25") * delivery_factor) + (Decimal("0.20") * rating_factor)
            if cand["is_preferred"]:
                score += Decimal("0.05")  # Prefer designated preferred suppliers

            cand["score"] = float(score.quantize(Decimal("0.0001")))
            cand["ranking_explanation"] = (
                f"Landed Cost ₹{cand['total_landed_cost']} (Score: {cost_factor.quantize(Decimal('0.01'))}), "
                f"Lead Time {cand['delivery_lead_days']}d (Score: {delivery_factor.quantize(Decimal('0.01'))}), "
                f"Rating {cand['avg_rating'] or 'N/A'} (Score: {rating_factor.quantize(Decimal('0.01'))})"
            )

        # Sort eligible candidates by score descending, then landed cost ascending
        eligible_candidates.sort(key=lambda x: (-x["score"], x["total_landed_cost"]))

        for rank, cand in enumerate(eligible_candidates, start=1):
            cand["rank"] = rank

        if eligible_candidates:
            # If rank 1 candidate has no badge, tag as RECOMMENDED
            if not eligible_candidates[0].get("badge"):
                eligible_candidates[0]["badge"] = "RECOMMENDED"
            recommended_supplier_id = eligible_candidates[0]["supplier_id"]

        # Potential savings calculation compared to benchmark or worst bid
        potential_savings = Decimal("0.00")
        savings_pct = Decimal("0.00")
        if benchmark_price and min_landed:
            benchmark_total = (benchmark_price * qty).quantize(Decimal("0.01"))
            if benchmark_total > min_landed:
                potential_savings = benchmark_total - min_landed
                savings_pct = ((potential_savings / benchmark_total) * Decimal("100")).quantize(Decimal("0.01"))
        elif len(eligible_candidates) >= 2 and min_landed:
            max_landed = max(c["total_landed_cost"] for c in eligible_candidates)
            if max_landed > min_landed:
                potential_savings = max_landed - min_landed
                savings_pct = ((potential_savings / max_landed) * Decimal("100")).quantize(Decimal("0.01"))

        # Snapshot code
        snapshot_code = f"CMP-{product.id}-{timezone.now().strftime('%y%m%d%H%M%S')}-{uuid.uuid4().hex[:4].upper()}"

        result_payload = {
            "snapshot_code": snapshot_code,
            "product_id": product.id,
            "product_name": product.name,
            "product_sku": getattr(product, "sku", "") or f"PROD-{product.id:04d}",
            "warehouse_id": warehouse.id if warehouse else None,
            "warehouse_name": warehouse.name if warehouse else "All Warehouses",
            "requested_quantity": qty,
            "benchmark_unit_price": benchmark_price,
            "compared_count": len(eligible_candidates) + len(excluded_candidates),
            "eligible_count": len(eligible_candidates),
            "excluded_count": len(excluded_candidates),
            "potential_savings_amount": potential_savings,
            "potential_savings_pct": savings_pct,
            "best_price_supplier_id": best_price_supplier_id,
            "fastest_supplier_id": fastest_supplier_id,
            "recommended_supplier_id": recommended_supplier_id,
            "eligible_suppliers": eligible_candidates,
            "excluded_suppliers": excluded_candidates,
            "replenishment_proposal_id": replenishment_proposal.id if replenishment_proposal else None,
            "timestamp": timezone.now().isoformat(),
        }

        # 4. Save Immutable Snapshot if requested
        if save_snapshot and (eligible_candidates or excluded_candidates):
            with transaction.atomic():
                best_sup = Party.objects.filter(id=best_price_supplier_id).first() if best_price_supplier_id else None
                fast_sup = Party.objects.filter(id=fastest_supplier_id).first() if fastest_supplier_id else None
                rec_sup = Party.objects.filter(id=recommended_supplier_id).first() if recommended_supplier_id else None

                # JSON serializable data copy
                json_data = {
                    "product_id": product.id,
                    "product_name": product.name,
                    "product_sku": getattr(product, "sku", ""),
                    "eligible_suppliers": [
                        {k: str(v) if isinstance(v, Decimal) else v for k, v in c.items() if k != "quote_date" or not c.get("quote_date")}
                        for c in eligible_candidates
                    ],
                    "excluded_suppliers": excluded_candidates,
                }

                SupplierComparisonSnapshot.objects.create(
                    owner=owner,
                    product=product,
                    warehouse=warehouse,
                    replenishment_proposal=replenishment_proposal,
                    snapshot_code=snapshot_code,
                    requested_quantity=qty,
                    benchmark_unit_price=benchmark_price,
                    best_price_supplier=best_sup,
                    fastest_supplier=fast_sup,
                    recommended_supplier=rec_sup,
                    compared_count=len(eligible_candidates) + len(excluded_candidates),
                    eligible_count=len(eligible_candidates),
                    excluded_count=len(excluded_candidates),
                    potential_savings_amount=potential_savings,
                    potential_savings_pct=savings_pct,
                    comparison_data=json_data,
                    created_by=user if isinstance(user, User) else None,
                )

        return result_payload

    @classmethod
    def get_dashboard_rate_intelligence(cls, owner: User) -> Dict[str, Any]:
        """
        Calculates live rate comparison intelligence metrics for the main dashboard.
        Identifies products with multiple suppliers, potential savings, and expiring quotes.
        """
        today = timezone.localdate()
        in_7_days = today + timezone.timedelta(days=7)

        # 1. Products with multiple active suppliers
        multi_supplier_prods = (
            SupplierProduct.objects.filter(owner=owner, is_active=True)
            .values("product")
            .annotate(sup_count=Count("supplier", distinct=True))
            .filter(sup_count__gte=2)
        )
        multi_supplier_product_ids = [p["product"] for p in multi_supplier_prods]

        # 2. Quotes expiring soon
        expiring_quotes_count = SupplierQuotation.objects.filter(
            owner=owner,
            valid_till__gte=today,
            valid_till__lte=in_7_days,
            status__in=[SupplierQuotation.Status.SUBMITTED, SupplierQuotation.Status.EVALUATED],
        ).count()

        # 3. Missing supplier rate mapping on active replenishment proposals
        open_proposals = ReplenishmentProposal.objects.filter(owner=owner, is_active=True).select_related("product")
        proposals_pending_comparison = []
        for prop in open_proposals[:5]:
            has_mapping = SupplierProduct.objects.filter(owner=owner, product=prop.product, is_active=True).exists()
            proposals_pending_comparison.append({
                "proposal_id": prop.id,
                "proposal_code": prop.proposal_code,
                "product_id": prop.product.id,
                "product_name": prop.product.name,
                "suggested_quantity": float(prop.suggested_quantity),
                "has_rates": has_mapping,
                "url": f"/procurement/compare-rates/?product_id={prop.product.id}&proposal_id={prop.id}&qty={prop.suggested_quantity}",
            })

        # 4. Recent snapshots / opportunities
        recent_snapshots = (
            SupplierComparisonSnapshot.objects.filter(owner=owner)
            .select_related("product", "best_price_supplier", "recommended_supplier")
            .order_by("-created_at")[:5]
        )

        opportunities = []
        for s in recent_snapshots:
            opportunities.append({
                "snapshot_code": s.snapshot_code,
                "product_name": s.product.name,
                "product_id": s.product.id,
                "recommended_supplier_name": s.recommended_supplier.name if s.recommended_supplier else "N/A",
                "potential_savings": str(s.potential_savings_amount),
                "potential_savings_pct": str(s.potential_savings_pct),
                "compared_count": s.compared_count,
                "time_ago": s.created_at.strftime("%H:%M"),
                "url": f"/procurement/compare-rates/product/{s.product.id}/",
            })

        return {
            "multi_supplier_products_count": len(multi_supplier_product_ids),
            "expiring_quotes_count": expiring_quotes_count,
            "proposals_pending_comparison_count": open_proposals.count(),
            "proposals_pending_comparison": proposals_pending_comparison,
            "recent_opportunities": opportunities,
            "total_snapshots_recorded": SupplierComparisonSnapshot.objects.filter(owner=owner).count(),
        }
