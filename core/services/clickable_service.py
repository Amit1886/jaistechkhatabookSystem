"""
Universal Clickable Content & Transaction 360 Source Traceability API & Helpers (Step 73.37).
Provides:
- AJAX/JSON source explanation endpoint for CREDIT / DEBIT / Transaction 360 drawers.
- Reusable Clickable Content tag library and helper utilities.
- Safe tenant-isolated permission enforcement.
"""
from decimal import Decimal
import logging
from typing import Any, Dict

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.views.decorators.http import require_GET

from bank_import.models import BankTransaction, BankAccount, BankImportLog
from ledger.models import LedgerTransaction, LedgerEntry
from commerce.models import Invoice, Payment, Order
from accounts.models import Expense
from core.services.business_context import authorize_user_permission
from core.services.transaction_360 import Transaction360Service

logger = logging.getLogger(__name__)

_REF_TYPE_PERMS = {
    "bank_transaction": ("reports_view", "billing_view"),
    "bank": ("reports_view", "billing_view"),
    "banktransaction": ("reports_view", "billing_view"),
    "ledger_transaction": ("reports_view", "billing_view"),
    "ledger": ("reports_view", "billing_view"),
    "ledgertransaction": ("reports_view", "billing_view"),
    "voucher": ("reports_view", "billing_view"),
    "invoice": ("billing_view", "orders_view"),
    "sales_invoice": ("billing_view", "orders_view"),
    "payment": ("billing_view", "orders_view"),
    "receipt": ("billing_view", "orders_view"),
    "expense": ("billing_view", "reports_view"),
    "khata_transaction": ("suppliers_view", "billing_view", "crm_view"),
    "khata": ("suppliers_view", "billing_view", "crm_view"),
    "party_transaction": ("suppliers_view", "billing_view", "crm_view"),
    "wallet_transaction": ("billing_view", "dashboard_view"),
    "wallet": ("billing_view", "dashboard_view"),
    "order": ("orders_view", "purchase_orders_view", "billing_view"),
    "sales_order": ("orders_view", "billing_view"),
    "stock_ledger": ("inventory_view", "reports_view"),
    "stock": ("inventory_view", "reports_view"),
    "party": ("suppliers_view", "crm_view", "billing_view"),
    "customer": ("crm_view", "billing_view", "suppliers_view"),
    "supplier": ("suppliers_view",),
}


@login_required
@require_GET
def transaction_source_explanation_api(request, ref_type: str, ref_id: int):
    """
    Step 73.37 / Phase 11A Hardened: Credit/Debit Source Explanation API.
    Returns financial origin & lineage for drawer inspection under strict tenant,
    RBAC, APGS, and ABAC authorization.
    """
    ref_type = str(ref_type).lower().strip()
    try:
        ref_id = int(ref_id)
        if ref_id <= 0:
            raise ValueError("Non-positive id")
    except (ValueError, TypeError):
        return JsonResponse({"status": "error", "message": "Invalid transaction reference ID."}, status=400)

    perm_keys = _REF_TYPE_PERMS.get(ref_type)
    if perm_keys is None:
        return JsonResponse({"status": "error", "message": "Unsupported transaction reference type."}, status=400)

    allowed, _ = authorize_user_permission(request.user, perm_keys, request=request)
    if not allowed:
        return JsonResponse(
            {"status": "forbidden", "message": "You do not have permission to inspect this record."},
            status=403,
        )

    # Resolve full Kundali via Transaction360Service (strictly owner-scoped)
    kundali = Transaction360Service.resolve_transaction_360(ref_type, ref_id, request.user)
    if not kundali.get("found"):
        return JsonResponse({
            "status": "not_found",
            "message": "Record not found or you lack permission to view it.",
            "source_status": "SOURCE NOT IDENTIFIED — INVESTIGATION REQUIRED",
        }, status=404)

    identity = kundali.get("identity", {})
    entities = kundali.get("entities", {})
    payment_source = kundali.get("payment_source") or {}
    financial_summary = kundali.get("financial_summary") or {}
    stages = kundali.get("stages", [])

    # Check IDFC defect flag if bank_transaction (already owner-verified above)
    is_idfc_parser_defect = False
    idfc_defect_info = None
    if ref_type in ("bank_transaction", "bank"):
        txn = BankTransaction.objects.filter(id=ref_id).first()
        if txn and txn.raw_payload and txn.raw_payload.get("parser_error_flag") == "PARSER_DEFECT_ZERO_AMOUNT":
            is_idfc_parser_defect = True
            idfc_defect_info = {
                "flag": "PARSER DEFECT — ZERO AMOUNT — RE-INGESTION REQUIRED",
                "import_batch_id": txn.raw_payload.get("import_batch_id", 13),
                "original_filename": txn.raw_payload.get("original_filename", "bank_statements/Transactions.csv"),
                "original_account_in_csv": txn.raw_payload.get("original_account_in_csv", "020201563824 (ICICI)"),
                "reingestion_required": txn.raw_payload.get("reingestion_required", True),
                "audit_note": txn.raw_payload.get("audit_note", ""),
                "warning": "Do not treat this ₹0 transaction as a genuine bank fact. CSV statement originates from ICICI Bank 020201563824, not IDFC Account #6."
            }

    # Build structured explanation payload
    direction = identity.get("direction", "both").lower()
    raw_amount = identity.get("amount", Decimal("0.00"))
    if callable(raw_amount):
        try:
            raw_amount = raw_amount()
        except Exception:
            raw_amount = Decimal("0.00")
    try:
        amount = Decimal(str(raw_amount)) if raw_amount is not None else Decimal("0.00")
    except Exception:
        amount = Decimal("0.00")
    
    # Identify linked voucher and journal entries
    voucher_info = None
    journal_entries = []
    for s in stages:
        if s.get("stage_num") == 3 and s.get("has_record"):
            voucher_info = {
                "id": s.get("record_id"),
                "url": s.get("url"),
                "details": s.get("details"),
                "status": s.get("status"),
            }
        elif s.get("stage_num") == 5 and s.get("entries"):
            journal_entries = s.get("entries", [])

    # Source statement verification
    source_explanation = {
        "status": "success",
        "ref_type": ref_type,
        "ref_id": ref_id,
        "identity": {
            "id": identity.get("id"),
            "transaction_number": identity.get("transaction_number"),
            "amount": float(amount) if amount is not None else 0.0,
            "currency": identity.get("currency", "INR"),
            "transaction_date": str(identity.get("transaction_date") or ""),
            "posting_date": str(identity.get("posting_date") or ""),
            "direction": direction.upper(),
            "status": identity.get("status"),
            "description": identity.get("description"),
            "reference_number": identity.get("reference_number"),
            "external_reference": identity.get("external_reference"),
            "running_balance": float(identity.get("running_balance")) if identity.get("running_balance") is not None else None,
            "created_by": identity.get("created_by"),
            "approved_by": identity.get("approved_by"),
            "source_module": identity.get("source_module"),
        },
        "entities": entities,
        "payment_source": payment_source,
        "voucher": voucher_info or {"status": "NO LINKED VOUCHER", "details": "Evidence Required / Unposted to GL"},
        "journal_entries": journal_entries,
        "financial_summary": {
            "is_balanced": financial_summary.get("is_balanced", False),
            "debit_total": float(financial_summary.get("debit_total", 0.0)),
            "credit_total": float(financial_summary.get("credit_total", 0.0)),
            "pnl_classification": financial_summary.get("pnl_classification"),
            "balance_sheet_classification": financial_summary.get("balance_sheet_classification"),
        },
        "reconciliation": {
            "status": identity.get("status"),
            "is_matched": kundali.get("status_badges", {}).get("bank_statement_matched", False),
            "is_commercially_settled": kundali.get("status_badges", {}).get("commercially_settled", False),
            "is_under_review": kundali.get("status_badges", {}).get("under_review", False),
        },
        "is_idfc_parser_defect": is_idfc_parser_defect,
        "idfc_defect_info": idfc_defect_info,
        "interactive_chain": kundali.get("interactive_chain", []),
        "full_360_url": reverse("universal_transaction_360", kwargs={"transaction_id": ref_id}) + f"?type={ref_type}",
    }

    # Determine explicit provenance state:
    # SOURCE VERIFIED, SOURCE PARTIALLY VERIFIED, SOURCE NOT IDENTIFIED — INVESTIGATION REQUIRED,
    # PARSER DEFECT — EVIDENCE REQUIRED, RECONCILIATION PENDING
    is_matched = kundali.get("status_badges", {}).get("bank_statement_matched", False)
    is_under_review = kundali.get("status_badges", {}).get("under_review", False)
    has_source = kundali.get("status_badges", {}).get("source_document_linked", False)

    if is_idfc_parser_defect:
        provenance_state = "PARSER DEFECT — EVIDENCE REQUIRED"
    elif is_matched and voucher_info and has_source:
        provenance_state = "SOURCE VERIFIED"
    elif voucher_info or has_source or (payment_source.get("reference") and not is_under_review):
        provenance_state = "SOURCE PARTIALLY VERIFIED"
    elif is_under_review:
        provenance_state = "SOURCE NOT IDENTIFIED — INVESTIGATION REQUIRED"
    else:
        provenance_state = "RECONCILIATION PENDING"

    # Explicit Credit / Debit Explanation Text
    if direction == "credit":
        if provenance_state == "SOURCE VERIFIED":
            source_explanation["source_headline"] = f"CREDIT SOURCE VERIFIED: Inflow of ₹{amount:,.2f} via {payment_source.get('source_type', 'Settlement / Collection')}"
        elif provenance_state == "SOURCE PARTIALLY VERIFIED":
            source_explanation["source_headline"] = f"CREDIT SOURCE PARTIALLY VERIFIED: Inflow of ₹{amount:,.2f} via {payment_source.get('source_type', 'Bank / Gateway')} (Voucher/Document Pending)"
        elif provenance_state == "PARSER DEFECT — EVIDENCE REQUIRED":
            source_explanation["source_headline"] = "PARSER DEFECT — EVIDENCE REQUIRED: Zero-amount transaction ingested due to statement format mismatch"
        else:
            source_explanation["source_headline"] = "SOURCE NOT IDENTIFIED — INVESTIGATION REQUIRED"
    elif direction == "debit":
        if provenance_state == "SOURCE VERIFIED":
            source_explanation["source_headline"] = f"DEBIT SOURCE VERIFIED: Outflow of ₹{amount:,.2f} via {payment_source.get('source_type', 'Operational Payment / Payout')}"
        elif provenance_state == "SOURCE PARTIALLY VERIFIED":
            source_explanation["source_headline"] = f"DEBIT SOURCE PARTIALLY VERIFIED: Outflow of ₹{amount:,.2f} via {payment_source.get('source_type', 'Bank / Cash')} (Allocation Pending)"
        elif provenance_state == "PARSER DEFECT — EVIDENCE REQUIRED":
            source_explanation["source_headline"] = "PARSER DEFECT — EVIDENCE REQUIRED: Zero-amount transaction ingested due to statement format mismatch"
        else:
            source_explanation["source_headline"] = "SOURCE NOT IDENTIFIED — INVESTIGATION REQUIRED"
    else:
        source_explanation["source_headline"] = f"DOUBLE ENTRY TRANSACTION: Face Value ₹{amount:,.2f}"

    source_explanation["provenance_state"] = provenance_state
    return JsonResponse(source_explanation)
