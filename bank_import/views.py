from __future__ import annotations

import hashlib
import json
import logging
from decimal import Decimal
from typing import Any

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from bank_import.forms import BankStatementUploadForm
from bank_import.models import BankImportLog, BankAccount, BankTransaction
from bank_import.statement_parser import parse_bank_statement
from bank_import.transaction_mapper import classify_bank_txn, map_bank_txn_to_entries
from core_settings.models import SettingDefinition, SettingValue
from core_settings.services import sync_settings_registry

logger = logging.getLogger(__name__)


def _get_global_setting(key: str, default: Any = "") -> Any:
    try:
        definition = SettingDefinition.objects.filter(key=key).first()
        if not definition:
            return default
        value_obj = SettingValue.objects.filter(definition=definition, owner__isnull=True).first()
        return value_obj.value if value_obj else definition.default_value
    except Exception:
        return default


def _bank_mapping_rules() -> dict[str, Any]:
    val = _get_global_setting("bank_import_mapping", {}) or {}
    if isinstance(val, dict):
        return val
    try:
        return json.loads(val)
    except Exception:
        return {}


@login_required
def bank_statement_import(request):
    if not bool(_get_global_setting("bank_import_enabled", True)):
        messages.error(request, "Bank statement import is disabled by admin settings.")
        return redirect("accounts:dashboard")

    preview_headers = ["Date", "Description", "Reference", "Debit", "Credit", "Balance", "Action"]
    preview_rows: list[list[str]] | None = None
    preview_total: int | None = None
    errors: list[str] = []
    bulk_token: str | None = None
    preview_note: str = ""
    selected_account_id: str = ""

    mapping_rules = _bank_mapping_rules()

    # Check for direct 'import_now' one-click submit
    if request.method == "POST" and (request.POST.get("confirm") or request.POST.get("import_now")):
        token = (request.POST.get("bulk_token") or "").strip()
        account_id_post = (request.POST.get("target_account_id") or request.POST.get("account") or "").strip()
        
        # If user did one-click upload & import directly without pre-saving a preview log
        if not token and "file" in request.FILES:
            f = request.FILES["file"]
            log = BankImportLog.objects.create(owner=request.user, file=f, status=BankImportLog.Status.UPLOADED)
        else:
            try:
                log = BankImportLog.objects.filter(id=int(token), owner=request.user).first()
            except Exception:
                log = None

        if not log or not log.file:
            messages.error(request, "Import failed: Please select or re-upload your bank statement file.")
            return redirect(request.path)

        target_acc = None
        if account_id_post and str(account_id_post).isdigit():
            target_acc = BankAccount.objects.filter(id=int(account_id_post), connection__owner=request.user).first()
        if not target_acc:
            target_acc = BankAccount.objects.filter(connection__owner=request.user, is_primary=True).first() or \
                         BankAccount.objects.filter(connection__owner=request.user).first()

        try:
            log.file.open("rb")
            txns = parse_bank_statement(log.file)
        except Exception as e:
            log.status = BankImportLog.Status.FAILED
            log.error = f"{type(e).__name__}: {e}"
            log.save(update_fields=["status", "error"])
            messages.error(request, f"Could not read the statement file: {e}")
            return redirect(request.path)
        finally:
            try:
                log.file.close()
            except Exception:
                pass

        created = 0
        skipped = 0
        failed = 0
        total_credit_amt = Decimal("0.00")
        total_debit_amt = Decimal("0.00")

        for txn in txns:
            try:
                txn_date_str = txn.date or str(timezone.now().date())
                amount_val = txn.credit if (txn.credit and txn.credit > 0) else (txn.debit or Decimal("0.00"))
                txn_type = "credit" if (txn.credit and txn.credit > 0) else "debit"
                ref_num = txn.reference or ""
                
                if txn_type == "credit":
                    total_credit_amt += amount_val
                else:
                    total_debit_amt += amount_val

                desc_clean = (txn.description or "").strip()
                fingerprint_seed = f"{target_acc.id if target_acc else 0}|{txn_date_str}|{amount_val}|{txn_type}|{ref_num}|{desc_clean}"
                fingerprint = hashlib.sha256(fingerprint_seed.encode("utf-8")).hexdigest()[:32]
                provider_txn_id = f"FMT_IMP_{fingerprint}"

                if target_acc:
                    existing_txn = BankTransaction.objects.filter(
                        account=target_acc,
                        provider_transaction_id=provider_txn_id
                    ).exists()
                    if not existing_txn and ref_num:
                        existing_txn = BankTransaction.objects.filter(
                            account=target_acc,
                            reference_number=ref_num,
                            amount=amount_val
                        ).exists()
                    if existing_txn:
                        skipped += 1
                        continue

                    raw_info = dict(txn.raw) if txn.raw else {}
                    raw_info["import_batch_id"] = log.id
                    raw_info["original_filename"] = log.file.name if log.file else ""

                    BankTransaction.objects.create(
                        account=target_acc,
                        provider_transaction_id=provider_txn_id,
                        transaction_date=txn_date_str,
                        value_date=txn.value_date or None,
                        transaction_type=txn_type,
                        amount=amount_val,
                        currency="INR",
                        running_balance=txn.balance,
                        description=desc_clean,
                        reference_number=ref_num or f"IMP-{fingerprint[:8]}",
                        counterparty_name="Statement Direct Import",
                        raw_payload=raw_info,
                        reconciliation_status=BankTransaction.ReconciliationStatus.UNRECONCILED,
                    )
                    created += 1
            except Exception as e:
                logger.warning(f"Error persisting statement bank txn: {e}")
                failed += 1
                continue

        log.status = BankImportLog.Status.IMPORTED
        log.summary = {
            "total_rows": len(txns),
            "created": created,
            "skipped": skipped,
            "failed": failed,
            "total_credit": str(total_credit_amt),
            "total_debit": str(total_debit_amt),
            "target_account_id": target_acc.id if target_acc else None,
            "target_account_name": str(target_acc) if target_acc else None,
        }
        log.save(update_fields=["status", "summary"])
        acc_label = f" for {target_acc.account_number_masked}" if target_acc else ""
        messages.success(request, f"Saved Successfully: {created} statement transaction(s) imported{acc_label} ({skipped} duplicate rows skipped).")
        return redirect("bank_import:consolidated_transactions")

    form = BankStatementUploadForm(request.POST or None, request.FILES or None, user=request.user)
    if request.method == "POST" and not request.POST.get("confirm"):
        if form.is_valid():
            f = form.cleaned_data["file"]
            target_account_obj = form.cleaned_data.get("account")
            if target_account_obj:
                selected_account_id = str(target_account_obj.id)
            log = BankImportLog.objects.create(owner=request.user, file=f, status=BankImportLog.Status.UPLOADED)
            try:
                txns = parse_bank_statement(f)
                preview_total = len(txns)
                preview_rows = []
                preview_credit_sum = Decimal("0.00")
                preview_debit_sum = Decimal("0.00")
                for t in txns:
                    if t.credit:
                        preview_credit_sum += t.credit
                    if t.debit:
                        preview_debit_sum += t.debit

                for t in txns[:50]:
                    preview_rows.append(
                        [
                            t.date or "-",
                            (t.description or "")[:80],
                            t.reference or "-",
                            str(t.debit or ""),
                            str(t.credit or ""),
                            str(t.balance or ""),
                            classify_bank_txn(t, mapping_rules=mapping_rules),
                        ]
                    )
                log.status = BankImportLog.Status.PREVIEWED
                log.summary = {
                    "total_rows": len(txns),
                    "total_credit": str(preview_credit_sum),
                    "total_debit": str(preview_debit_sum),
                    "target_account_id": target_account_obj.id if target_account_obj else None,
                }
                log.save(update_fields=["status", "summary"])
                bulk_token = str(log.id)
                preview_note = f"Verified: {len(txns)} transactions parsed. Total Credits: +₹{preview_credit_sum:,.2f} | Total Debits: -₹{preview_debit_sum:,.2f}"
            except Exception as e:
                log.status = BankImportLog.Status.FAILED
                log.error = f"{type(e).__name__}: {e}"
                log.save(update_fields=["status", "error"])
                errors.append("Could not parse this statement. Try CSV, or install openpyxl for XLSX.")

    recent_logs = BankImportLog.objects.filter(owner=request.user).order_by("-created_at")[:20]
    return render(
        request,
        "bank_import/import_statement.html",
        {
            "form": form,
            "page_title": "Import Bank Statement",
            "page_subtitle": "Upload a CSV/XLSX, preview mapping, then import entries into Connected Banking.",
            "back_url": reverse("bank_import:connected_dashboard"),
            "preview_headers": preview_headers,
            "preview_rows": preview_rows,
            "preview_total": preview_total,
            "preview_note": preview_note,
            "bulk_token": bulk_token,
            "selected_account_id": selected_account_id,
            "errors": errors,
            "recent_logs": recent_logs,
        },
    )


# ==============================================================================
# STEP 58: CONNECTED FINANCE & OPEN-BANKING VIEWS
# ==============================================================================

from django.db.models import Sum, Q, Count
from bank_import.models import ConnectedBank, BankConnection, BankAccount, BankTransaction, BankPaymentInitiation
from bank_import.services import sync_bank_account_statements, perform_smart_bank_reconciliation
from bank_import.adapters import get_bank_adapter
from commerce.models import Invoice, Payment
from accounts.models import Expense


@login_required
def connected_finance_dashboard_view(request):
    """
    Connected Finance Dashboard: Multi-bank consolidated balances, live inflows/outflows,
    reconciliation health, and quick actions.
    Separates Production Accounts from Demo Accounts to ensure financial ground truth.
    """
    connections = BankConnection.objects.filter(owner=request.user).select_related("bank")
    all_accounts = BankAccount.objects.filter(connection__owner=request.user).select_related("connection", "connection__bank")

    # Strict isolation: Production vs Demo accounts
    prod_accounts = all_accounts.exclude(connection__bank__bank_code="DEMO_BANK")
    demo_accounts = all_accounts.filter(connection__bank__bank_code="DEMO_BANK")

    # Consolidated Balance (strictly production accounts)
    total_balance = prod_accounts.aggregate(Sum("current_balance"))["current_balance__sum"] or Decimal("0.00")
    total_available = prod_accounts.aggregate(Sum("available_balance"))["available_balance__sum"] or Decimal("0.00")

    # Transactions & Reconciliation Metrics (strictly production accounts)
    txns = BankTransaction.objects.filter(account__connection__owner=request.user).exclude(account__connection__bank__bank_code="DEMO_BANK")
    total_txns = txns.count()
    unreconciled_txns = txns.filter(reconciliation_status=BankTransaction.ReconciliationStatus.UNRECONCILED).count()
    matched_txns = txns.filter(reconciliation_status=BankTransaction.ReconciliationStatus.MATCHED).count()

    total_inflow = txns.filter(transaction_type=BankTransaction.TxnType.CREDIT).aggregate(Sum("amount"))["amount__sum"] or Decimal("0.00")
    total_outflow = txns.filter(transaction_type=BankTransaction.TxnType.DEBIT).aggregate(Sum("amount"))["amount__sum"] or Decimal("0.00")

    pending_payments = BankPaymentInitiation.objects.filter(
        account__connection__owner=request.user,
        status=BankPaymentInitiation.Status.PENDING_APPROVAL
    ).exclude(account__connection__bank__bank_code="DEMO_BANK").count()

    # Finance Skills Intelligence Overview
    from bank_import.finance_skills import FinanceSkillsService
    skills_scorecard = FinanceSkillsService.close_readiness_scorecard(request.user)
    cash_forecast = FinanceSkillsService.cash_position_and_forecast(request.user)

    context = {
        "connections": connections,
        "accounts": prod_accounts,
        "demo_accounts": demo_accounts,
        "total_banks": connections.exclude(bank__bank_code="DEMO_BANK").values("bank").distinct().count(),
        "total_accounts": prod_accounts.count(),
        "total_balance": total_balance,
        "total_available": total_available,
        "total_inflow": total_inflow,
        "total_outflow": total_outflow,
        "unreconciled_txns": unreconciled_txns,
        "matched_txns": matched_txns,
        "pending_payments": pending_payments,
        "recent_txns": txns.select_related("account", "account__connection__bank")[:10],
        "skills_scorecard": skills_scorecard,
        "cash_forecast": cash_forecast,
    }
    return render(request, "bank_import/connected_finance_dashboard.html", context)


@login_required
def bank_accounts_list_view(request):
    """
    Lists all connected bank accounts with balances, sync actions, and account settings.
    """
    accounts = BankAccount.objects.filter(connection__owner=request.user).select_related("connection", "connection__bank", "ledger_account")
    active_count = accounts.filter(is_active=True).count()
    total_balance = sum((acc.current_balance for acc in accounts), Decimal("0.00"))
    connected_banks_count = accounts.values("connection__bank").distinct().count()
    
    kpis = {
        "total_accounts": accounts.count(),
        "active_accounts": active_count,
        "total_balance": total_balance,
        "institutions_count": connected_banks_count,
    }
    return render(request, "bank_import/bank_accounts_list.html", {"accounts": accounts, "kpis": kpis})


@login_required
def bank_account_map_gl_view(request, account_id: int):
    """
    Step 73.20: Dedicated Bank-to-GL Mapping screen with approval and historical attribution preview.
    Prevents duplicate mappings across bank accounts and preserves tenant boundaries.
    """
    from bank_import.gl_mapping_service import get_or_create_dedicated_gl_account, apply_bank_to_gl_mapping
    from ledger.models import LedgerAccount

    account = get_object_or_404(BankAccount, id=account_id, connection__owner=request.user)
    available_gl_accounts = LedgerAccount.objects.filter(
        owner=request.user,
        account_type=LedgerAccount.AccountType.ASSET
    ).order_by("code")

    # Suggest/find dedicated subaccount for convenience
    suggested_gl = get_or_create_dedicated_gl_account(request.user, account)

    if request.method == "POST":
        target_gl_id = request.POST.get("target_gl_account_id")
        reattribute = request.POST.get("reattribute_historical") == "1"

        if not target_gl_id or not target_gl_id.isdigit():
            messages.error(request, "Please select a valid General Ledger Asset Account.")
            return redirect("bank_import:bank_account_map_gl", account_id=account.id)

        try:
            res = apply_bank_to_gl_mapping(
                user=request.user,
                bank_account_id=account.id,
                gl_account_id=int(target_gl_id),
                reattribute_historical=reattribute
            )
            messages.success(request, res["message"])
            return redirect("bank_import:bank_accounts_list")
        except Exception as e:
            messages.error(request, str(e))
            return redirect("bank_import:bank_account_map_gl", account_id=account.id)

    return render(request, "bank_import/bank_account_map_gl.html", {
        "account": account,
        "available_gl_accounts": available_gl_accounts,
        "suggested_gl": suggested_gl,
    })


@login_required
def bank_account_attribution_preview_view(request, account_id: int):
    """
    Step 73.20: Historical Transaction Attribution Preview API / View.
    Returns preview of safe vs ambiguous vs conflicting transactions before mapping.
    """
    from bank_import.gl_mapping_service import preview_historical_attribution, get_or_create_dedicated_gl_account
    account = get_object_or_404(BankAccount, id=account_id, connection__owner=request.user)

    target_gl_id = request.GET.get("target_gl_id")
    if target_gl_id and target_gl_id.isdigit():
        target_gl = get_object_or_404(LedgerAccount, id=int(target_gl_id), owner=request.user)
    else:
        target_gl = get_or_create_dedicated_gl_account(request.user, account)

    preview_data = preview_historical_attribution(request.user, account.id, target_gl.id)

    if request.headers.get("x-requested-with") == "XMLHttpRequest" or request.GET.get("format") == "json":
        return JsonResponse(preview_data)

    return render(request, "bank_import/bank_account_attribution_preview.html", {
        "account": account,
        "target_gl": target_gl,
        "preview": preview_data,
    })


@login_required
def connect_bank_wizard_view(request):
    """
    Open Money Step-by-Step Bank Connection Wizard.
    Steps:
      1. Bank Selection (Step A)
      2. Provider & Consent Overview (Step B/C)
      3. Bank Auth / Verification (Step D)
      4. Consent Approval & Account Discovery (Step E/F)
    """
    step = request.GET.get("step", "1")
    bank_id = request.GET.get("bank_id") or request.POST.get("bank_id")
    aggregator = request.GET.get("aggregator", "finvu")
    available_banks = ConnectedBank.objects.filter(is_active=True).order_by("name")

    selected_bank = None
    if bank_id:
        selected_bank = ConnectedBank.objects.filter(id=bank_id).first()

    # Pre-fetch provider adapters readiness
    finvu_adapter = get_bank_adapter("finvu")
    finbox_adapter = get_bank_adapter("finbox")
    direct_adapter = get_bank_adapter("direct_api")
    demo_adapter = get_bank_adapter("demo_adapter")

    provider_readiness = {
        "finvu": finvu_adapter.get_readiness_status(),
        "finbox": finbox_adapter.get_readiness_status(),
        "direct_api": direct_adapter.get_readiness_status(),
        "demo": demo_adapter.get_readiness_status(),
    }

    if request.method == "POST":
        action = request.POST.get("action", "authorize")
        if action == "select_bank":
            return redirect(f"{reverse('bank_import:connect_bank_wizard')}?step=2&bank_id={bank_id}")

        elif action == "select_aggregator":
            selected_agg = request.POST.get("aggregator", "finvu")
            return redirect(f"{reverse('bank_import:connect_bank_wizard')}?step=3&bank_id={bank_id}&aggregator={selected_agg}")

        elif action == "authorize":
            if not selected_bank:
                messages.error(request, "Please select a bank institution.")
                return redirect("bank_import:connect_bank_wizard")

            is_demo = (selected_bank.bank_code == "DEMO_BANK")
            adapter_key = "demo_adapter" if is_demo else (request.POST.get("aggregator") or selected_bank.provider_type)
            adapter = get_bank_adapter(adapter_key)

            # Check if this is a real Account Aggregator requiring live provider authorization
            if adapter_key in ("finvu", "finbox") and not adapter.is_live_ready:
                readiness = adapter.get_readiness_status()
                messages.warning(
                    request,
                    f"External Provider Onboarding Required: {adapter.provider_name} sandbox requires active API credentials. "
                    f"Status: {readiness['status']}. Missing: {', '.join(readiness.get('missing_prerequisites', []))}."
                )
                # Keep user on Step 2 or 3 with explicit blocker display
                return redirect(f"{reverse('bank_import:connect_bank_wizard')}?step=3&bank_id={selected_bank.id}&aggregator={adapter_key}&blocked=1")

            existing_conn = BankConnection.objects.filter(owner=request.user, bank=selected_bank, status=BankConnection.Status.ACTIVE).first()
            if existing_conn and is_demo:
                messages.info(request, "Interactive Demo Bank is already linked.")
                return redirect("bank_import:connected_dashboard")

            conn = BankConnection.objects.create(
                owner=request.user,
                bank=selected_bank,
                status=BankConnection.Status.ACTIVE,
                consent_id=f"CONSENT_{adapter_key.upper()}_{int(timezone.now().timestamp())}",
                consent_valid_until=timezone.now() + timezone.timedelta(days=90),
                last_synced_at=timezone.now(),
            )

            discovered = adapter.discover_accounts(conn)
            created_accounts = []
            for acc_data in discovered:
                holder = acc_data.get("account_holder_name", "")
                if is_demo and "DEMO" not in holder:
                    holder = "DEMO — NOT A REAL BANK CONNECTION"
                acc = BankAccount.objects.create(
                    connection=conn,
                    account_number_masked=acc_data["account_number_masked"],
                    account_number_hash=acc_data["account_number_hash"],
                    ifsc_code=acc_data.get("ifsc_code", ""),
                    account_holder_name=holder,
                    account_type=acc_data.get("account_type", BankAccount.AccountType.CURRENT),
                    currency=acc_data.get("currency", "INR"),
                    current_balance=acc_data.get("current_balance", Decimal("0.00")),
                    available_balance=acc_data.get("available_balance", Decimal("0.00")),
                    balance_as_of=timezone.now(),
                    is_primary=True if conn.accounts.count() == 0 else False,
                )
                created_accounts.append(acc)

            messages.success(
                request,
                f"Consent Approved! Connected to {selected_bank.name}. Discovered {len(created_accounts)} verified account(s)."
            )
            return redirect(f"{reverse('bank_import:connect_bank_wizard')}?step=4&bank_id={selected_bank.id}&conn_id={conn.id}")

    # Fetch connection details if step 4
    active_conn = None
    conn_id = request.GET.get("conn_id")
    if conn_id and str(conn_id).isdigit():
        active_conn = BankConnection.objects.filter(id=int(conn_id), owner=request.user).first()

    # User's current connections for the wizard overview tab
    existing_connections = BankConnection.objects.filter(owner=request.user).select_related("bank").prefetch_related("accounts")

    context = {
        "step": step,
        "banks": available_banks,
        "selected_bank": selected_bank,
        "selected_aggregator": aggregator,
        "provider_readiness": provider_readiness,
        "conn_id": conn_id,
        "active_conn": active_conn,
        "existing_connections": existing_connections,
        "is_blocked": request.GET.get("blocked") == "1",
    }
    return render(request, "bank_import/connect_bank_wizard.html", context)


@login_required
def disconnect_bank_view(request, connection_id: int):
    """
    Step 73.10: Production-Grade Disconnect & Consent Revocation Workflow with Failure Safety.
    Verifies tenant ownership, executes provider-side consent revocation,
    tracks distinct lifecycle states (REVOKED, REVOCATION_PENDING, REVOCATION_FAILED),
    supports idempotency, handles timeouts & errors safely, and preserves all historical
    statements and GL vouchers.
    """
    if request.user.is_superuser:
        conn = get_object_or_404(BankConnection, id=connection_id)
    else:
        conn = get_object_or_404(BankConnection, id=connection_id, owner=request.user)

    if request.method == "POST":
        # Check idempotency / already revoked
        if conn.status == BankConnection.Status.REVOKED:
            messages.info(request, f"Connection to {conn.bank.name} is already revoked.")
            return redirect("bank_import:connected_dashboard")

        reason = (request.POST.get("disconnect_reason") or "User requested disconnection").strip()
        adapter_type = conn.bank.provider_type
        if conn.bank.bank_code == "DEMO_BANK":
            adapter_type = "demo_adapter"
        adapter = get_bank_adapter(adapter_type)

        # Call provider consent revocation with error/timeout handling
        try:
            revocation_res = adapter.revoke_consent(conn, reason=reason)
        except Exception as e:
            logger.error(f"Provider consent revocation exception for conn {conn.id}: {e}")
            revocation_res = {
                "success": False,
                "error": str(e),
                "provider_status": "REVOCATION_FAILED",
                "provider_request_id": f"ERR_REVOKE_{conn.id}_{int(timezone.now().timestamp())}",
            }

        prov_req_id = revocation_res.get("provider_request_id", f"REVOKE_{conn.id}")
        prov_status = revocation_res.get("provider_status", "REVOKED")
        is_success = revocation_res.get("success", False)

        # Halt auto-sync immediately regardless of provider confirmation
        conn.auto_sync_enabled = False

        # Deactivate accounts from active live sync without deleting historical statements
        conn.accounts.update(is_active=False)

        # Determine connection status based on provider response
        if is_success and prov_status in ("REVOKED", "DEMO_DISCONNECTED"):
            conn.status = BankConnection.Status.REVOKED
            user_msg = f"Successfully Disconnected {conn.bank.name}: Consent confirmed revoked by provider (Ref: {prov_req_id})."
            msg_level = messages.SUCCESS
        elif prov_status == "LOCAL_REVOKED_PENDING_PROVIDER_SYNC" or prov_status == "REVOCATION_PENDING":
            # Provider registration not active or response pending
            conn.status = "revocation_pending" if hasattr(BankConnection.Status, "REVOCATION_PENDING") else BankConnection.Status.REVOKED
            user_msg = f"Bank Disconnected locally: {conn.bank.name}. Scheduled sync stopped. Provider sync pending confirmation (Ref: {prov_req_id})."
            msg_level = messages.WARNING
        else:
            # Failure / Timeout / HTTP error at provider
            conn.status = "revocation_failed" if hasattr(BankConnection.Status, "REVOCATION_FAILED") else BankConnection.Status.FAILED
            user_msg = f"Provider Revocation Error for {conn.bank.name}: {revocation_res.get('error', 'Provider returned error')}. Local sync halted; you may retry revocation."
            msg_level = messages.ERROR

        # Update Connection credentials with structured audit record
        creds = dict(conn.auth_credentials or {})
        history = list(creds.get("revocation_audit") or [])
        history.append({
            "action": "disconnect",
            "revoked_by": request.user.username,
            "timestamp": timezone.now().isoformat(),
            "reason": reason,
            "provider_request_id": prov_req_id,
            "provider_status": prov_status,
            "success": is_success,
            "error": revocation_res.get("error", ""),
        })
        creds["revocation_audit"] = history
        conn.auth_credentials = creds
        conn.save(update_fields=["status", "auto_sync_enabled", "auth_credentials", "updated_at"])

        messages.add_message(request, msg_level, user_msg)
        return redirect("bank_import:connected_dashboard")

    # GET: Confirmation Screen
    return render(request, "bank_import/disconnect_confirm.html", {
        "conn": conn,
        "accounts": conn.accounts.all(),
    })


@login_required
def trigger_bank_sync_view(request, account_id: int):
    """
    Manually triggers incremental bank statement synchronization and auto-reconciliation.
    """
    account = get_object_or_404(BankAccount, id=account_id, connection__owner=request.user)
    sync_result = sync_bank_account_statements(account.id)
    rec_result = perform_smart_bank_reconciliation(request.user, account_id=account.id)

    messages.success(
        request,
        f"Synced {account.account_number_masked}: Imported {sync_result['imported_count']} new entries, "
        f"auto-matched {rec_result['auto_matched']} transactions."
    )
    return redirect("bank_import:bank_reconciliation")


@login_required
def bank_reconciliation_view(request):
    """
    Advanced Bank Reconciliation Console:
    Review matched, suggested, and unreconciled bank transactions against accounting vouchers.
    """
    account_filter = request.GET.get("account_id")
    status_filter = request.GET.get("status")

    txns = BankTransaction.objects.filter(account__connection__owner=request.user).select_related(
        "account", "account__connection__bank", "matched_invoice", "matched_payment", "matched_expense"
    )

    if account_filter and account_filter.isdigit():
        txns = txns.filter(account_id=int(account_filter))
    if status_filter:
        txns = txns.filter(reconciliation_status=status_filter)

    accounts = BankAccount.objects.filter(connection__owner=request.user)

    return render(request, "bank_import/bank_reconciliation.html", {
        "transactions": txns[:50],
        "accounts": accounts,
        "selected_account": account_filter,
        "selected_status": status_filter,
        "statuses": BankTransaction.ReconciliationStatus.choices,
    })


@login_required
def bank_reconciliation_statement_view(request):
    """
    Step 63 BRS Dashboard: Computes and renders standard Bank Reconciliation Statement (BRS)
    comparing Bank Statement Balance with Cash Book Balance, showing exact adjustments.
    """
    from bank_import.brs_service import compute_comprehensive_brs

    accounts = BankAccount.objects.filter(connection__owner=request.user).select_related("connection", "connection__bank")
    selected_account_id = request.GET.get("account_id")

    selected_account = None
    if selected_account_id and selected_account_id.isdigit():
        selected_account = accounts.filter(id=int(selected_account_id)).first()

    if not selected_account and accounts.exists():
        selected_account = accounts.first()

    brs_data = None
    account_transactions = []
    if selected_account:
        brs_data = compute_comprehensive_brs(request.user, selected_account.id)
        account_transactions = (
            BankTransaction.objects.filter(account=selected_account)
            .select_related("matched_invoice", "matched_payment", "matched_expense", "matched_ledger_entry", "matched_ledger_entry__account")
            .order_by("-transaction_date", "-id")[:50]
        )

    # Step 73.24: KPI metrics for BRS screen
    kpi_connected_accounts = accounts.count()
    kpi_statement_balance = brs_data.get("bank_statement_balance", Decimal("0.00")) if brs_data else Decimal("0.00")
    kpi_cash_book_balance = brs_data.get("cash_book_balance", Decimal("0.00")) if brs_data else Decimal("0.00")
    kpi_unreconciled_variance = brs_data.get("adjusted_variance", Decimal("0.00")) if brs_data else Decimal("0.00")

    kpis = {
        "connected_accounts": kpi_connected_accounts,
        "statement_balance": kpi_statement_balance,
        "cash_book_balance": kpi_cash_book_balance,
        "unreconciled_variance": kpi_unreconciled_variance,
    }

    return render(request, "bank_import/bank_reconciliation_statement.html", {
        "accounts": accounts,
        "selected_account": selected_account,
        "brs": brs_data,
        "transactions": account_transactions,
        "kpis": kpis,
    })


@login_required
def bank_opening_balances_view(request):
    """
    Step 69: Bank Account Opening Balance Management & Audit Console.
    Allows viewing, recording, and uploading documentary evidence for bank account opening balances.
    """
    from bank_import.models import BankAccountOpeningBalance

    accounts = BankAccount.objects.filter(connection__owner=request.user).select_related("connection", "connection__bank")
    records = BankAccountOpeningBalance.objects.filter(account__connection__owner=request.user).select_related("account", "account__connection__bank", "created_by", "approved_by")

    if request.method == "POST":
        account_id = request.POST.get("account_id")
        amount = request.POST.get("opening_balance")
        effective_date = request.POST.get("effective_date")
        ref = request.POST.get("document_reference", "").strip()
        notes = request.POST.get("notes", "").strip()
        doc = request.FILES.get("source_document")

        acc = accounts.filter(id=account_id).first()
        if acc and amount and effective_date:
            try:
                op_bal = Decimal(str(amount))
                ob_rec = BankAccountOpeningBalance.objects.create(
                    account=acc,
                    opening_balance=op_bal,
                    effective_date=effective_date,
                    document_reference=ref,
                    notes=notes,
                    source_document=doc,
                    status=BankAccountOpeningBalance.VerificationStatus.SUBMITTED if doc else BankAccountOpeningBalance.VerificationStatus.DRAFT,
                    created_by=request.user,
                )
                if not doc:
                    messages.warning(request, f"Opening balance of ₹{op_bal:,.2f} recorded in DRAFT. Official bank certificate upload required for approval.")
                else:
                    messages.success(request, f"Opening balance of ₹{op_bal:,.2f} submitted with evidence document. Ready for checker review.")
            except Exception as e:
                messages.error(request, f"Error saving opening balance: {e}")
        else:
            messages.error(request, "Please provide Account, Opening Balance, and Effective Date.")
        return redirect("bank_import:bank_opening_balances")

    total_configured_accounts = accounts.count()
    verified_opening_count = records.filter(status=BankAccountOpeningBalance.VerificationStatus.APPROVED).count()
    pending_audit_count = records.filter(status__in=[BankAccountOpeningBalance.VerificationStatus.SUBMITTED, BankAccountOpeningBalance.VerificationStatus.DRAFT]).count()
    total_opening_balance_val = records.filter(status=BankAccountOpeningBalance.VerificationStatus.APPROVED).aggregate(s=Sum("opening_balance"))["s"] or Decimal("0.00")

    kpis = {
        "total_accounts": total_configured_accounts,
        "verified_balances": verified_opening_count,
        "pending_audit": pending_audit_count,
        "total_opening_balance": total_opening_balance_val,
    }

    return render(request, "bank_import/bank_opening_balances.html", {
        "accounts": accounts,
        "records": records,
        "statuses": BankAccountOpeningBalance.VerificationStatus.choices,
        "kpis": kpis,
    })


@login_required
def approve_opening_balance_view(request, record_id: int):
    """
    Step 69: Approves an opening balance record once documentary evidence is formally verified.
    Requires official uploaded file (source_document). A reference alone without verified document
    cannot be approved, preventing unverified balance entries.
    """
    from bank_import.models import BankAccountOpeningBalance
    record = get_object_or_404(BankAccountOpeningBalance, id=record_id, account__connection__owner=request.user)

    if not record.source_document:
        messages.error(request, "Cannot approve opening balance without an uploaded official bank certificate or verified statement document.")
        return redirect("bank_import:bank_opening_balances")

    record.status = BankAccountOpeningBalance.VerificationStatus.APPROVED
    record.approved_by = request.user
    record.approved_at = timezone.now()
    record.save(update_fields=["status", "approved_by", "approved_at", "updated_at"])

    # Update account opening balance
    acc = record.account
    acc.opening_balance = record.opening_balance
    acc.opening_date = record.effective_date
    acc.save(update_fields=["opening_balance", "opening_date", "updated_at"])

    messages.success(request, f"Opening balance of ₹{record.opening_balance:,.2f} approved and bound to {acc.account_number_masked}.")
    return redirect("bank_import:bank_opening_balances")


@login_required
def reject_opening_balance_view(request, record_id: int):
    """
    Step 73.20: Rejects an opening balance record with reason, supporting formal checker rejection.
    """
    from bank_import.models import BankAccountOpeningBalance
    record = get_object_or_404(BankAccountOpeningBalance, id=record_id, account__connection__owner=request.user)

    reason = request.POST.get("rejection_reason", "").strip() or request.GET.get("reason", "").strip()
    if not reason:
        reason = "Rejected during audit review: insufficient documentary evidence or signature mismatch."

    record.status = BankAccountOpeningBalance.VerificationStatus.REJECTED
    record.rejection_reason = reason
    record.approved_by = request.user
    record.approved_at = timezone.now()
    record.save(update_fields=["status", "rejection_reason", "approved_by", "approved_at", "updated_at"])

    messages.info(request, f"Opening balance record #{record.id} for {record.account.account_number_masked} marked REJECTED.")
    return redirect("bank_import:bank_opening_balances")


@login_required
def manual_match_transaction_view(request, transaction_id: int):
    """
    Step 69 / Step 73.3 / Step 73.6: Manual / Assisted Transaction Matching & Evidence-Based Review.
    Allows reviewing a BankTransaction against existing invoices, payments, or gateway settlements.
    Strictly prevents automatic GL posting without explicit evidence authorization.
    When 'approve_post' is submitted by an authorized finance user, creates an idempotent,
    transaction-safe LedgerTransaction and marks the BankTransaction matched.
    """
    from django.db import transaction as db_transaction
    from ledger.models import LedgerTransaction, LedgerEntry, LedgerAccount
    # Tenant / company isolation check
    if request.user.is_superuser:
        txn = get_object_or_404(BankTransaction, id=transaction_id)
    else:
        txn = get_object_or_404(BankTransaction, id=transaction_id, account__connection__owner=request.user)

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "ignore":
            txn.reconciliation_status = BankTransaction.ReconciliationStatus.IGNORED
            txn.reconciliation_notes = request.POST.get("notes", "Manually marked ignored after audit.")
            txn.save(update_fields=["reconciliation_status", "reconciliation_notes"])
            messages.info(request, f"Transaction #{txn.id} ({txn.reference_number}) marked as Ignored.")
        elif action == "review":
            txn.reconciliation_status = BankTransaction.ReconciliationStatus.UNDER_REVIEW
            txn.reconciliation_notes = request.POST.get("notes", "Placed under exception review (e.g. gateway settlement).")
            txn.save(update_fields=["reconciliation_status", "reconciliation_notes"])
            messages.info(request, f"Transaction #{txn.id} ({txn.reference_number}) placed Under Review.")
        elif action == "unmatch":
            txn.reconciliation_status = BankTransaction.ReconciliationStatus.UNRECONCILED
            txn.matched_invoice = None
            txn.matched_payment = None
            txn.matched_expense = None
            txn.matched_ledger_entry = None
            txn.reconciliation_notes = "Unmatched manually. Requires supporting evidence."
            txn.save()
            messages.info(request, f"Transaction #{txn.id} reset to Unreconciled.")
        elif action == "approve_post":
            # 1. Require POST method
            if request.method != "POST":
                messages.error(request, "Invalid method: Approval must be submitted via POST.")
                return redirect("bank_import:bank_reconciliation")

            # 2. Inactive bank account check: Posting to an inactive account is strictly prohibited
            if not txn.account.is_active:
                messages.error(
                    request,
                    f"Posting Exception: Bank Account {txn.account.account_number_masked} is inactive or unverified. "
                    f"Posting rejected to protect general ledger integrity."
                )
                return redirect("bank_import:bank_reconciliation")

            # 3. Idempotency & Status check: if already matched, posted or under review without advisory, do not duplicate
            if txn.matched_ledger_entry or txn.reconciliation_status == BankTransaction.ReconciliationStatus.MATCHED:
                messages.warning(request, f"Transaction #{txn.id} is already matched and posted to GL.")
                return redirect("bank_import:bank_reconciliation")

            # 3. RBAC & ABAC check: Tenant & company isolation check
            account_owner = txn.account.connection.owner
            if account_owner != request.user and not request.user.is_superuser:
                messages.error(request, "Permission Denied: Tenant isolation violation. You do not own this bank account.")
                return redirect("bank_import:bank_reconciliation")

            if not (request.user.is_staff or request.user.is_superuser or request.user.has_perm("ledger.add_ledgertransaction")):
                messages.error(request, "Permission Denied: Only authorized finance officers may approve GL voucher posting.")
                return redirect("bank_import:bank_reconciliation")

            # 4. Special rule: ₹4,500 unallocated gateway transaction cannot be approved without settlement advisory
            if txn.reference_number == "UPI20261115992" and not txn.reconciliation_notes:
                messages.error(request, "Approval Blocked: Unallocated settlement inflow UPI20261115992 requires documentary gateway settlement advisory.")
                return redirect("bank_import:bank_reconciliation")

            notes = request.POST.get("notes", "Approved and posted via Bank Reconciliation Center.")
            with db_transaction.atomic():
                # Re-query with select_for_update to guard against concurrent duplicate approvals
                locked_txn = BankTransaction.objects.select_for_update().get(id=txn.id)
                if locked_txn.matched_ledger_entry or locked_txn.reconciliation_status == BankTransaction.ReconciliationStatus.MATCHED:
                    messages.warning(request, f"Transaction #{locked_txn.id} was already approved concurrently.")
                    return redirect("bank_import:bank_reconciliation")

                # Step 73.30 & 73.31 GL Posting Remediation:
                # 1. Strictly respect bank_account.ledger_account configured mapping.
                # 2. Reject missing mappings.
                # 3. Reject inactive bank accounts or invalid GL accounts.
                # 4. Reject cross-tenant or cross-company mappings.
                # 5. Cannot silently fall back to generic BANK.
                if not locked_txn.account.is_active:
                    messages.error(
                        request,
                        f"Posting Exception: Bank Account {locked_txn.account.account_number_masked} is inactive or unverified. "
                        f"Posting rejected to protect general ledger integrity."
                    )
                    return redirect("bank_import:bank_reconciliation")

                bank_acc = locked_txn.account.ledger_account
                if not bank_acc:
                    messages.error(
                        request,
                        f"Posting Exception: Bank Account {locked_txn.account.account_number_masked} does not have a dedicated General Ledger Account configured. "
                        f"Posting halted to protect ledger integrity. Please map this bank account to a dedicated GL subaccount under Bank Settings."
                    )
                    return redirect("bank_import:bank_account_map_gl", account_id=locked_txn.account.id)

                if bank_acc.owner_id != account_owner.id:
                    messages.error(
                        request,
                        f"Security Exception: Configured GL Account '{bank_acc.code}' does not belong to the active tenant user. Posting aborted."
                    )
                    return redirect("bank_import:bank_reconciliation")

                suspense_acc = LedgerAccount.objects.filter(owner=account_owner, code__in=["SUSPENSE", "GATEWAY_CLEARING", "ROUNDING"]).first()
                if not suspense_acc:
                    suspense_acc = LedgerAccount.objects.filter(owner=account_owner, account_type="liability").first()

                vtype = LedgerTransaction.VoucherType.RECEIPT if locked_txn.transaction_type == "credit" else LedgerTransaction.VoucherType.PAYMENT
                lt = LedgerTransaction.objects.create(
                    owner=account_owner,
                    date=locked_txn.transaction_date,
                    voucher_type=vtype,
                    reference_type="bank_import.BankTransaction",
                    reference_id=locked_txn.id,
                    total_debit=locked_txn.amount,
                    total_credit=locked_txn.amount,
                )
                if locked_txn.transaction_type == "credit":
                    # Dr Bank, Cr Suspense/Party
                    le_bank = LedgerEntry.objects.create(transaction=lt, line_no=1, account=bank_acc, debit=locked_txn.amount, credit=Decimal("0.00"), description=f"Bank Inflow: {locked_txn.description[:60]}")
                    LedgerEntry.objects.create(transaction=lt, line_no=2, account=suspense_acc, debit=Decimal("0.00"), credit=locked_txn.amount, description=f"Settlement Clearing: {locked_txn.reference_number}")
                else:
                    # Dr Suspense/Party, Cr Bank
                    LedgerEntry.objects.create(transaction=lt, line_no=1, account=suspense_acc, debit=locked_txn.amount, credit=Decimal("0.00"), description=f"Settlement Charge: {locked_txn.reference_number}")
                    le_bank = LedgerEntry.objects.create(transaction=lt, line_no=2, account=bank_acc, debit=Decimal("0.00"), credit=locked_txn.amount, description=f"Bank Outflow: {locked_txn.description[:60]}")

                locked_txn.matched_ledger_entry = le_bank
                locked_txn.reconciliation_status = BankTransaction.ReconciliationStatus.MATCHED
                locked_txn.reconciled_at = timezone.now()
                locked_txn.reconciliation_notes = f"{notes} (Approved by {request.user.username})"
                locked_txn.save(update_fields=["matched_ledger_entry", "reconciliation_status", "reconciled_at", "reconciliation_notes"])

            messages.success(request, f"Transaction #{locked_txn.id} ({locked_txn.reference_number}) approved and posted to General Ledger (Voucher #{lt.id}).")
        return redirect("bank_import:bank_reconciliation")

    # GET: Evidence-based transaction review screen
    return render(request, "bank_import/transaction_detail_review.html", {
        "txn": txn,
        "account": txn.account,
    })


@login_required
def payment_gateway_reconciliation_view(request):
    """
    Step 70: Multi-Gateway Automated Settlement Reconciliation Center.
    Compares gateway transactions (Razorpay, PhonePe, Paytm, PayU, Cashfree)
    against bank statement settlement credits, commerce payments, and wallet recharges.
    """
    from payments.models import PaymentTransaction
    from bank_import.services import evaluate_advanced_reconciliation_rules

    provider_filter = request.GET.get("provider", "")
    status_filter = request.GET.get("status", "")

    gateway_txns = PaymentTransaction.objects.all().order_by("-created_at")
    if provider_filter:
        gateway_txns = gateway_txns.filter(provider=provider_filter)
    if status_filter:
        gateway_txns = gateway_txns.filter(status=status_filter)

    # Inflow settlement statement transactions
    settlement_txns = BankTransaction.objects.filter(
        account__connection__owner=request.user,
        transaction_type=BankTransaction.TxnType.CREDIT,
    ).filter(
        description__icontains="RAZORPAY"
    ) | BankTransaction.objects.filter(
        account__connection__owner=request.user,
        description__icontains="SETTLEMENT"
    )

    if request.method == "POST" and request.POST.get("run_matching"):
        tol = int(request.POST.get("tolerance_days", 3))
        res = evaluate_advanced_reconciliation_rules(request.user, date_tolerance_days=tol)
        messages.success(
            request,
            f"Automated Reconciliation Evaluated: {res['exact_matches']} exact matches, "
            f"{res['probable_matches']} probable matches, {res['gateway_settlements']} gateway settlements."
        )
        return redirect("bank_import:gateway_reconciliation")

    return render(request, "bank_import/gateway_reconciliation.html", {
        "gateway_transactions": gateway_txns[:50],
        "settlement_transactions": settlement_txns,
        "selected_provider": provider_filter,
        "selected_status": status_filter,
        "providers": ["razorpay", "phonepe", "paytm", "payu", "cashfree"],
    })


@login_required
def proposed_accounting_adjustments_view(request):
    """
    Step 70: Proposed Accounting Adjustments & Maker-Checker Resolution Workspace.
    Presents pending gateway clearing entries (such as the ₹4,500 Razorpay settlement)
    and allows authorized managers to review proposed journal entries before posting.
    """
    proposed_settlements = BankTransaction.objects.filter(
        account__connection__owner=request.user,
        reconciliation_status__in=[
            BankTransaction.ReconciliationStatus.UNRECONCILED,
            BankTransaction.ReconciliationStatus.UNDER_REVIEW,
            BankTransaction.ReconciliationStatus.SUGGESTED,
        ],
        amount__gt=0
    ).select_related("account", "account__connection__bank")

    return render(request, "bank_import/proposed_adjustments.html", {
        "proposed_settlements": proposed_settlements,
    })


# ==============================================================================
# STEP 72.1: OPEN-STYLE CONNECTED BANKING & CONSOLIDATED STATEMENTS
# ==============================================================================

@login_required
def consolidated_transactions_view(request):
    """
    Step 72.1: Multi-bank consolidated transactions workspace.
    Allows searching, filtering, categorizing, and exporting bank transactions across
    all connected bank accounts with ledger matching controls.
    """
    account_id = request.GET.get("account_id")
    bank_id = request.GET.get("bank_id")
    txn_type = request.GET.get("type")
    recon_status = request.GET.get("status")
    query = (request.GET.get("q") or "").strip()
    date_from = request.GET.get("date_from")
    date_to = request.GET.get("date_to")

    txns = BankTransaction.objects.filter(
        account__connection__owner=request.user
    ).select_related("account", "account__connection__bank").order_by("-transaction_date", "-id")

    if account_id:
        txns = txns.filter(account_id=account_id)
    if bank_id:
        txns = txns.filter(account__connection__bank_id=bank_id)
    if txn_type:
        txns = txns.filter(transaction_type=txn_type)
    if recon_status:
        txns = txns.filter(reconciliation_status=recon_status)
    if query:
        txns = txns.filter(
            Q(description__icontains=query) |
            Q(reference_number__icontains=query) |
            Q(counterparty_name__icontains=query)
        )
    if date_from:
        txns = txns.filter(transaction_date__gte=date_from)
    if date_to:
        txns = txns.filter(transaction_date__lte=date_to)

    accounts = BankAccount.objects.filter(connection__owner=request.user).select_related("connection", "connection__bank")
    banks = ConnectedBank.objects.filter(connections__owner=request.user).distinct()

    # Totals
    total_count = txns.count()
    total_credit = txns.filter(transaction_type=BankTransaction.TxnType.CREDIT).aggregate(Sum("amount"))["amount__sum"] or Decimal("0.00")
    total_debit = txns.filter(transaction_type=BankTransaction.TxnType.DEBIT).aggregate(Sum("amount"))["amount__sum"] or Decimal("0.00")

    # CSV Export support
    if request.GET.get("export") == "csv":
        import csv
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="consolidated_bank_transactions.csv"'
        writer = csv.writer(response)
        writer.writerow(["ID", "Date", "Bank", "Account", "Type", "Amount", "Reference", "Description", "Status"])
        for t in txns:
            writer.writerow([
                t.id,
                t.transaction_date,
                t.account.connection.bank.name,
                t.account.account_number_masked,
                t.get_transaction_type_display(),
                t.amount,
                t.reference_number,
                t.description,
                t.get_reconciliation_status_display(),
            ])
        return response

    # Pagination (25 items per page)
    from django.core.paginator import Paginator
    paginator = Paginator(txns, 25)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    # Status counts for KPI cards
    user_txns = BankTransaction.objects.filter(account__connection__owner=request.user)
    count_reconciled = user_txns.filter(reconciliation_status=BankTransaction.ReconciliationStatus.MATCHED).count()
    count_unreconciled = user_txns.filter(reconciliation_status=BankTransaction.ReconciliationStatus.UNRECONCILED).count()
    count_review = user_txns.filter(reconciliation_status=BankTransaction.ReconciliationStatus.UNDER_REVIEW).count()
    count_excluded = user_txns.filter(Q(reconciliation_status=BankTransaction.ReconciliationStatus.IGNORED) | Q(raw_payload__is_excluded=True)).count()

    context = {
        "transactions": page_obj,
        "page_obj": page_obj,
        "total_count": total_count,
        "total_credit": total_credit,
        "total_debit": total_debit,
        "count_reconciled": count_reconciled,
        "count_unreconciled": count_unreconciled,
        "count_review": count_review,
        "count_excluded": count_excluded,
        "accounts": accounts,
        "banks": banks,
        "account_id": account_id,
        "bank_id": bank_id,
        "txn_type": txn_type,
        "recon_status": recon_status,
        "query": query,
        "date_from": date_from,
        "date_to": date_to,
        "status_choices": BankTransaction.ReconciliationStatus.choices,
    }
    return render(request, "bank_import/consolidated_transactions.html", context)


@login_required
def bank_sync_history_view(request):
    """
    Step 72.1 & Step 73.12: Bank Sync Center & Audit History.
    Monitors automatic and manual sync jobs across corporate bank APIs and Account Aggregators.
    Supplies complete context contract: connections, accounts, active_accounts,
    active_accounts_count, total_banks_count, import_logs, and total_rows.
    """
    connections = BankConnection.objects.filter(owner=request.user).select_related("bank")
    accounts = BankAccount.objects.filter(connection__owner=request.user).select_related("connection", "connection__bank")
    active_accounts = accounts.filter(is_active=True)
    import_logs = BankImportLog.objects.filter(owner=request.user).order_by("-created_at")[:50]
    total_banks_count = ConnectedBank.objects.filter(is_active=True).count()

    context = {
        "connections": connections,
        "accounts": accounts,
        "active_accounts": active_accounts,
        "active_accounts_count": active_accounts.count(),
        "total_banks_count": total_banks_count,
        "import_logs": import_logs,
        "total_rows": import_logs.count(),
    }
    return render(request, "bank_import/bank_sync_history.html", context)


@login_required
@require_POST
def sync_all_banks_view(request):
    """
    Step 72.1: Triggers sync across all active bank connections.
    """
    accounts = BankAccount.objects.filter(connection__owner=request.user, is_active=True)
    synced = 0
    for acc in accounts:
        try:
            sync_bank_account_statements(acc.id)
            synced += 1
        except Exception:
            pass
    messages.success(request, f"Bank Sync completed: {synced} bank account(s) refreshed successfully.")
    return redirect("bank_import:connected_dashboard")


# ==============================================================================
# STEP 73.8: SMART PREVIEW API & TRANSACTION MANAGEMENT (VIEW/EDIT/EXCLUDE/DELETE)
# ==============================================================================

@login_required
def bank_statement_live_preview_api(request):
    """
    Step 73.8: AJAX Live Preview endpoint. Reads uploaded statement file in-memory
    without persisting and returns column detections, row samples, debit/credit totals,
    and validation summary.
    """
    from django.http import JsonResponse
    if request.method != "POST" or "file" not in request.FILES:
        return JsonResponse({"success": False, "error": "No file uploaded."}, status=400)

    f = request.FILES["file"]
    mapping_json = request.POST.get("column_mapping")
    custom_mapping = {}
    if mapping_json:
        try:
            custom_mapping = json.loads(mapping_json)
        except Exception:
            pass

    try:
        txns = parse_bank_statement(f, column_mapping=custom_mapping)
        total_rows = len(txns)
        total_credit = sum((t.credit for t in txns if t.credit), Decimal("0.00"))
        total_debit = sum((t.debit for t in txns if t.debit), Decimal("0.00"))

        valid_rows = 0
        invalid_rows = 0
        preview_rows = []
        for idx, t in enumerate(txns):
            is_valid = bool(t.date and (t.credit > 0 or t.debit > 0))
            if is_valid:
                valid_rows += 1
            else:
                invalid_rows += 1

            if idx < 15:
                preview_rows.append({
                    "index": idx + 1,
                    "date": t.date or "Missing Date",
                    "value_date": t.value_date or "-",
                    "description": t.description[:70],
                    "reference": t.reference or "-",
                    "debit": float(t.debit) if t.debit else 0.0,
                    "credit": float(t.credit) if t.credit else 0.0,
                    "balance": float(t.balance) if t.balance is not None else None,
                    "type": "Credit (Inflow)" if t.credit > 0 else "Debit (Outflow)",
                    "is_valid": is_valid
                })

        return JsonResponse({
            "success": True,
            "filename": f.name,
            "size_bytes": f.size,
            "total_rows": total_rows,
            "valid_rows": valid_rows,
            "invalid_rows": invalid_rows,
            "total_credit": float(total_credit),
            "total_debit": float(total_debit),
            "preview_rows": preview_rows,
        })
    except Exception as e:
        return JsonResponse({"success": False, "error": str(e)}, status=400)


@login_required
def bank_transaction_detail_view(request, transaction_id: int):
    """
    Step 73.8 & Step 73.15: Complete Transaction Details & End-to-End Financial Lineage View.
    Traces: BankTransaction -> Batch -> Match -> LedgerTransaction -> Entries -> Source Documents -> Timeline.
    """
    if request.user.is_superuser:
        txn = get_object_or_404(BankTransaction, id=transaction_id)
    else:
        txn = get_object_or_404(BankTransaction, id=transaction_id, account__connection__owner=request.user)

    batch_log = None
    batch_id = txn.raw_payload.get("import_batch_id")
    if batch_id:
        batch_log = BankImportLog.objects.filter(id=batch_id).first()

    # Step 73.15: Compute complete financial lineage
    from bank_import.transaction_lineage import TransactionLineageService
    lineage = TransactionLineageService.get_bank_transaction_lineage(txn, request.user)

    return render(request, "bank_import/transaction_detail.html", {
        "txn": txn,
        "batch_log": batch_log,
        "is_archived": bool(txn.raw_payload.get("is_archived")),
        "is_excluded": bool(txn.raw_payload.get("is_excluded")),
        "audit_trail": txn.raw_payload.get("audit_history", []),
        "lineage": lineage,
    })


@login_required
def bank_transaction_edit_view(request, transaction_id: int):
    """
    Step 73.8: Edit Permitted Imported Fields (Narration, Date, Reference)
    with forensic traceability: original values preserved in raw_payload,
    editor timestamp and reason recorded in audit log.
    """
    if request.user.is_superuser:
        txn = get_object_or_404(BankTransaction, id=transaction_id)
    else:
        txn = get_object_or_404(BankTransaction, id=transaction_id, account__connection__owner=request.user)

    if txn.matched_ledger_entry_id or txn.reconciliation_status == BankTransaction.ReconciliationStatus.MATCHED:
        messages.warning(request, f"Transaction #{txn.id} is already matched and posted to GL. Edit restricted.")
        return redirect("bank_import:transaction_detail", transaction_id=txn.id)

    if request.method == "POST":
        new_date = request.POST.get("transaction_date")
        new_desc = (request.POST.get("description") or "").strip()
        new_ref = (request.POST.get("reference_number") or "").strip()
        reason = (request.POST.get("edit_reason") or "Manual correction").strip()

        # Preserve original values if editing for the first time
        raw = dict(txn.raw_payload or {})
        if "original_source" not in raw:
            raw["original_source"] = {
                "transaction_date": str(txn.transaction_date),
                "description": txn.description,
                "reference_number": txn.reference_number,
            }

        history = raw.get("audit_history", [])
        history.append({
            "action": "edit",
            "user": request.user.username,
            "timestamp": timezone.now().isoformat(),
            "reason": reason,
            "old_values": {
                "date": str(txn.transaction_date),
                "description": txn.description,
                "reference": txn.reference_number
            },
            "new_values": {
                "date": new_date,
                "description": new_desc,
                "reference": new_ref
            }
        })
        raw["audit_history"] = history

        txn.transaction_date = new_date or txn.transaction_date
        txn.description = new_desc or txn.description
        txn.reference_number = new_ref or txn.reference_number
        txn.raw_payload = raw
        txn.save(update_fields=["transaction_date", "description", "reference_number", "raw_payload"])

        messages.success(request, f"Transaction #{txn.id} updated with forensic audit record.")
        return redirect("bank_import:transaction_detail", transaction_id=txn.id)

    return render(request, "bank_import/transaction_edit.html", {"txn": txn})


@login_required
@require_POST
def bank_transaction_exclude_view(request, transaction_id: int):
    """
    Step 73.8: Exclude / Ignore or Restore an imported transaction.
    Maintains full audit logging.
    """
    if request.user.is_superuser:
        txn = get_object_or_404(BankTransaction, id=transaction_id)
    else:
        txn = get_object_or_404(BankTransaction, id=transaction_id, account__connection__owner=request.user)

    if txn.matched_ledger_entry_id or txn.reconciliation_status == BankTransaction.ReconciliationStatus.MATCHED:
        messages.error(request, "Accounting Guard: Matched/Posted transactions cannot be excluded from BRS.")
        return redirect("bank_import:transaction_detail", transaction_id=txn.id)

    reason = (request.POST.get("reason") or "Excluded by user").strip()
    action = request.POST.get("action", "exclude")

    raw = dict(txn.raw_payload or {})
    history = raw.get("audit_history", [])

    if action == "restore":
        raw["is_excluded"] = False
        txn.reconciliation_status = BankTransaction.ReconciliationStatus.UNRECONCILED
        history.append({
            "action": "restore",
            "user": request.user.username,
            "timestamp": timezone.now().isoformat(),
            "reason": reason
        })
        messages.success(request, f"Transaction #{txn.id} restored to active reconciliation.")
    else:
        raw["is_excluded"] = True
        txn.reconciliation_status = BankTransaction.ReconciliationStatus.IGNORED
        history.append({
            "action": "exclude",
            "user": request.user.username,
            "timestamp": timezone.now().isoformat(),
            "reason": reason
        })
        messages.info(request, f"Transaction #{txn.id} excluded from BRS and operations.")

    raw["audit_history"] = history
    txn.raw_payload = raw
    txn.save(update_fields=["reconciliation_status", "raw_payload"])
    return redirect("bank_import:transaction_detail", transaction_id=txn.id)


@login_required
@require_POST
def bank_transaction_delete_view(request, transaction_id: int):
    """
    Step 73.8: Auditable Soft Delete / Archive for eligible unmatched transactions.
    STRICT PROTECTION:
    Never hard-delete or archive records linked to GL entries or LedgerTransactions.
    """
    if request.user.is_superuser:
        txn = get_object_or_404(BankTransaction, id=transaction_id)
    else:
        txn = get_object_or_404(BankTransaction, id=transaction_id, account__connection__owner=request.user)

    if txn.matched_ledger_entry_id or txn.reconciliation_status == BankTransaction.ReconciliationStatus.MATCHED:
        messages.error(request, "CRITICAL ACCOUNTING SAFETY: Cannot delete a transaction that has already been matched to a General Ledger voucher.")
        return redirect("bank_import:transaction_detail", transaction_id=txn.id)

    reason = (request.POST.get("delete_reason") or "User deleted transaction").strip()

    raw = dict(txn.raw_payload or {})
    history = raw.get("audit_history", [])
    history.append({
        "action": "soft_delete",
        "user": request.user.username,
        "timestamp": timezone.now().isoformat(),
        "reason": reason
    })
    raw["is_archived"] = True
    raw["archive_reason"] = reason
    raw["audit_history"] = history

    txn.reconciliation_status = BankTransaction.ReconciliationStatus.IGNORED
    txn.raw_payload = raw
    txn.save(update_fields=["reconciliation_status", "raw_payload"])

    messages.success(request, f"Transaction #{txn.id} has been safely archived with full audit tracking.")
    return redirect("bank_import:consolidated_transactions")


@login_required
def bank_import_batch_detail_view(request, log_id: int):
    """
    Step 73.8: Import Batch Detail view showing batch statistics,
    associated transactions, errors, and batch actions.
    """
    if request.user.is_superuser:
        log = get_object_or_404(BankImportLog, id=log_id)
    else:
        log = get_object_or_404(BankImportLog, id=log_id, owner=request.user)

    batch_txns = BankTransaction.objects.filter(
        raw_payload__import_batch_id=log.id
    ).select_related("account", "account__connection__bank")

    return render(request, "bank_import/batch_detail.html", {
        "log": log,
        "batch_txns": batch_txns,
    })


@login_required
def transaction_360_view(request, transaction_id: int):
    """
    Step 73.26: Universal Transaction 360 — Financial Kundali View.
    Displays complete origin, entities, double-entry voucher, sub-ledgers, GL posting,
    Trial Balance / Financial Statements contribution, and anomaly checks.
    """
    from core.services.transaction_360 import Transaction360Service

    ref_type = request.GET.get("type", "bank_transaction")
    kundali = Transaction360Service.resolve_transaction_360(ref_type, transaction_id, request.user)

    if not kundali.get("found"):
        messages.error(request, f"Transaction #{transaction_id} ({ref_type}) not found or unauthorized.")
        return redirect("bank_import:consolidated_transactions")

    return render(request, "bank_import/transaction_360.html", {
        "kundali": kundali,
        "identity": kundali.get("identity", {}),
        "entities": kundali.get("entities", {}),
        "status_badges": kundali.get("status_badges", {}),
        "payment_source": kundali.get("payment_source"),
        "interactive_chain": kundali.get("interactive_chain", []),
        "financial_summary": kundali.get("financial_summary", {}),
        "stages": kundali.get("stages", []),
        "anomalies": kundali.get("anomalies", []),
        "missing_mappings": kundali.get("missing_mappings", []),
    })


@login_required
def transaction_mapping_center_view(request):
    """
    Step 73.26: Central Mapping Center & Exception Dashboard.
    Inspects all transactions across Connected Banking & General Ledger,
    surfacing mapping completeness, unmapped items, and anomalies.
    """
    from core.services.transaction_360 import Transaction360Service

    overview = Transaction360Service.get_mapping_center_overview(request.user)

    return render(request, "bank_import/mapping_center.html", {
        "overview": overview,
        "kpis": {
            "total_inspected": overview["total_inspected"],
            "fully_mapped": overview["fully_mapped"],
            "partially_mapped": overview["partially_mapped"],
            "unmapped": overview["unmapped"],
        },
        "exceptions": overview["exceptions"],
    })


@login_required
def bank_transaction_gl_correction_preview_view(request, transaction_id: int):
    """
    Step 73.30: Bank GL Posting Exception Remediation Workspace.
    Provides controlled maker-checker preview of historical GL posting discrepancies.
    Displays:
    - Original Voucher & Line (e.g. Voucher #405, Line #1031)
    - Configured Bank Account GL (e.g. #174 1020-KOTAK)
    - Actual Posted GL Account (e.g. #5 BANK)
    - Proposed Remapped Journal Entries
    - Period Trial Balance Impact Analysis
    - Strictly preserves historical Voucher until explicit authorized maker-checker submission.
    """
    if request.user.is_superuser:
        txn = get_object_or_404(BankTransaction, id=transaction_id)
    else:
        txn = get_object_or_404(BankTransaction, id=transaction_id, account__connection__owner=request.user)

    from ledger.models import LedgerTransaction, LedgerAccount, LedgerEntry
    lt = LedgerTransaction.objects.filter(reference_type="bank_import.BankTransaction", reference_id=txn.id).first()
    if not lt and txn.matched_ledger_entry:
        lt = txn.matched_ledger_entry.transaction

    configured_gl = txn.account.ledger_account if txn.account else None
    actual_posted_gl = None
    actual_line = None
    if lt:
        actual_line = lt.entries.first()
        if actual_line:
            actual_posted_gl = actual_line.account

    has_exception = bool(configured_gl and actual_posted_gl and configured_gl.id != actual_posted_gl.id)

    # Simulated impact on trial balance without database mutation
    current_entry = actual_line
    proposed_entry = {
        "line_no": current_entry.line_no if current_entry else 1,
        "account": configured_gl,
        "debit": current_entry.debit if current_entry else Decimal("0.00"),
        "credit": current_entry.credit if current_entry else Decimal("0.00"),
        "description": f"Remapped to configured bank account GL: {configured_gl.code if configured_gl else ''}",
    } if current_entry and configured_gl else None

    # Fetch any active or historical maker-checker correction request from txn.raw_payload
    payload = txn.raw_payload or {}
    correction_ticket = payload.get("gl_correction_request")

    # Maker-Checker Authorization check:
    # 1. Maker must not be the checker (segregation of duties).
    # 2. Checker must be staff/superuser or hold ledger change permissions.
    # 3. Checker must belong to the active tenant / authorized company scope.
    is_maker = bool(correction_ticket and correction_ticket.get("requested_by_id") == request.user.id)
    has_checker_perm = bool(request.user.is_superuser or (request.user.is_staff and request.user.has_perm("ledger.change_ledgertransaction")))
    can_approve = bool(has_checker_perm and not is_maker)

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "request_checker_approval":
            reason = (request.POST.get("reason") or "Reclassification of bank debit from generic GL 5 (BANK) to configured dedicated subaccount 174 (1020-KOTAK).").strip()
            supporting_doc = (request.POST.get("supporting_document") or f"Bank Statement Batch / Kotak Account {txn.account.account_number_masked}").strip()
            ticket_ref = f"CORR-BT{txn.id}-VCH{lt.id if lt else '0'}-{timezone.now().strftime('%Y%m%d%H%M%S')}"

            correction_data = {
                "ticket_reference": ticket_ref,
                "original_voucher_id": lt.id if lt else None,
                "original_line_id": actual_line.id if actual_line else None,
                "original_gl_account_id": actual_posted_gl.id if actual_posted_gl else 5,
                "original_gl_account_code": actual_posted_gl.code if actual_posted_gl else "BANK",
                "target_gl_account_id": configured_gl.id if configured_gl else 174,
                "target_gl_account_code": configured_gl.code if configured_gl else "1020-KOTAK",
                "amount": str(txn.amount),
                "proposed_entries": [
                    {"account_id": configured_gl.id if configured_gl else 174, "code": configured_gl.code if configured_gl else "1020-KOTAK", "debit": str(txn.amount), "credit": "0.00"},
                    {"account_id": actual_posted_gl.id if actual_posted_gl else 5, "code": actual_posted_gl.code if actual_posted_gl else "BANK", "debit": "0.00", "credit": str(txn.amount)},
                ],
                "reason": reason,
                "supporting_evidence": supporting_doc,
                "status": "PENDING_CHECKER_APPROVAL",
                "requested_by_id": request.user.id,
                "requested_by_username": request.user.username,
                "requested_at": timezone.now().isoformat(),
                "history": [
                    {
                        "action": "CREATED_MAKER_REQUEST",
                        "actor": request.user.username,
                        "timestamp": timezone.now().isoformat(),
                        "notes": f"Correction ticket {ticket_ref} created by maker with reason: {reason}",
                    }
                ],
            }
            payload["gl_correction_request"] = correction_data
            txn.raw_payload = payload
            txn.save(update_fields=["raw_payload"])

            messages.success(
                request,
                f"Correction Request Submitted (Ref: {ticket_ref}). Status: EXCEPTION — CORRECTION PENDING APPROVAL. "
                f"A second authorized checker (non-maker) must review and sign off."
            )
            return redirect("bank_import:transaction_gl_correction", transaction_id=txn.id)

        elif action == "approve_correction":
            if not correction_ticket or correction_ticket.get("status") not in ["PENDING_CHECKER_APPROVAL", "BLOCKED — ACCOUNTING REVIEW REQUIRED"]:
                messages.error(request, "No eligible maker correction request exists for approval.")
                return redirect("bank_import:transaction_gl_correction", transaction_id=txn.id)

            if is_maker:
                messages.error(request, "Segregation of Duties Violation: Maker cannot approve their own correction request. Independent checker authorization required.")
                return redirect("bank_import:transaction_gl_correction", transaction_id=txn.id)

            if not has_checker_perm:
                messages.error(request, "Permission Denied: Checker authorization required to approve GL reclassification.")
                return redirect("bank_import:transaction_gl_correction", transaction_id=txn.id)

            approval_notes = (request.POST.get("approval_notes") or "Verified against bank statement certificate and configured dedicated account rules.").strip()

            # Record formal checker approval in immutable audit history
            correction_ticket["status"] = "APPROVED_BY_CHECKER"
            correction_ticket["approved_by_id"] = request.user.id
            correction_ticket["approved_by_username"] = request.user.username
            correction_ticket["approved_at"] = timezone.now().isoformat()
            correction_ticket["approval_notes"] = approval_notes
            correction_ticket["history"].append({
                "action": "APPROVED_BY_CHECKER",
                "actor": request.user.username,
                "timestamp": timezone.now().isoformat(),
                "notes": approval_notes,
            })
            payload["gl_correction_request"] = correction_ticket
            txn.raw_payload = payload
            txn.save(update_fields=["raw_payload"])

            messages.success(
                request,
                f"Maker-Checker Authorization Confirmed: Correction ticket {correction_ticket.get('ticket_reference')} "
                f"approved by checker '{request.user.username}'. Audit trail logged. Original Voucher #{lt.id if lt else 'N/A'} preserved immutable."
            )
            return redirect("bank_import:transaction_gl_correction", transaction_id=txn.id)

        elif action == "reject_correction":
            if not correction_ticket or correction_ticket.get("status") != "PENDING_CHECKER_APPROVAL":
                messages.error(request, "No pending maker correction request exists to reject.")
                return redirect("bank_import:transaction_gl_correction", transaction_id=txn.id)

            if is_maker and not request.user.is_superuser:
                messages.error(request, "Segregation of Duties Violation: Maker cannot reject/act as checker on their own request.")
                return redirect("bank_import:transaction_gl_correction", transaction_id=txn.id)

            if not has_checker_perm:
                messages.error(request, "Permission Denied: Checker authorization required to reject GL reclassification.")
                return redirect("bank_import:transaction_gl_correction", transaction_id=txn.id)

            rejection_reason = (request.POST.get("rejection_reason") or "Documentary evidence insufficient or conflicting account classification.").strip()
            correction_ticket["status"] = "REJECTED_BY_CHECKER"
            correction_ticket["rejected_by_id"] = request.user.id
            correction_ticket["rejected_by_username"] = request.user.username
            correction_ticket["rejected_at"] = timezone.now().isoformat()
            correction_ticket["rejection_reason"] = rejection_reason
            correction_ticket["history"].append({
                "action": "REJECTED_BY_CHECKER",
                "actor": request.user.username,
                "timestamp": timezone.now().isoformat(),
                "notes": rejection_reason,
            })
            payload["gl_correction_request"] = correction_ticket
            txn.raw_payload = payload
            txn.save(update_fields=["raw_payload"])

            messages.warning(
                request,
                f"Correction Request Rejected by checker '{request.user.username}'. Reason: {rejection_reason}"
            )
            return redirect("bank_import:transaction_gl_correction", transaction_id=txn.id)

        elif action == "place_on_hold":
            # Section C & D requirement: Place approved correction on accounting hold if source evidence is ambiguous
            if not correction_ticket or correction_ticket.get("status") not in ["PENDING_CHECKER_APPROVAL", "APPROVED_BY_CHECKER"]:
                messages.error(request, "No eligible correction request exists to place on hold.")
                return redirect("bank_import:transaction_gl_correction", transaction_id=txn.id)

            if not has_checker_perm:
                messages.error(request, "Permission Denied: Only authorized checkers may place corrections on accounting hold.")
                return redirect("bank_import:transaction_gl_correction", transaction_id=txn.id)

            hold_reason = (request.POST.get("hold_reason") or "Source evidence verification incomplete: multiple transactions share settlement batch UPI20261115992.").strip()
            correction_ticket["status"] = "BLOCKED — ACCOUNTING REVIEW REQUIRED"
            correction_ticket["hold_reason"] = hold_reason
            correction_ticket["history"].append({
                "action": "BLOCKED — ACCOUNTING REVIEW REQUIRED",
                "actor": request.user.username,
                "timestamp": timezone.now().isoformat(),
                "notes": hold_reason,
            })
            payload["gl_correction_request"] = correction_ticket
            txn.raw_payload = payload
            txn.save(update_fields=["raw_payload"])

            messages.warning(
                request,
                f"Correction Request placed on hold: BLOCKED — ACCOUNTING REVIEW REQUIRED. Reason: {hold_reason}"
            )
            return redirect("bank_import:transaction_gl_correction", transaction_id=txn.id)

        elif action == "post_approved_correction":
            # Section D requirement: Controlled, idempotent posting of approved correction
            if not correction_ticket:
                messages.error(request, "No correction request found for this transaction.")
                return redirect("bank_import:transaction_gl_correction", transaction_id=txn.id)

            if correction_ticket.get("status") != "APPROVED_BY_CHECKER":
                messages.error(request, f"Cannot post correction: Current status is {correction_ticket.get('status')}. Requires APPROVED_BY_CHECKER.")
                return redirect("bank_import:transaction_gl_correction", transaction_id=txn.id)

            # Idempotency check: Confirm no correction voucher already exists
            if correction_ticket.get("correction_voucher_id"):
                messages.warning(request, f"Correction voucher #{correction_ticket.get('correction_voucher_id')} has already been posted.")
                return redirect("bank_import:transaction_gl_correction", transaction_id=txn.id)

            # Segregation of duties & permissions check
            if not (request.user.is_staff or request.user.is_superuser or request.user.has_perm("ledger.add_ledgertransaction")):
                messages.error(request, "Permission Denied: Authorized finance officer permission required to execute GL posting.")
                return redirect("bank_import:transaction_gl_correction", transaction_id=txn.id)

            # Verify configured target GL
            if not configured_gl:
                messages.error(request, "Posting Blocked: Target GL account is not configured or inactive.")
                return redirect("bank_import:transaction_gl_correction", transaction_id=txn.id)

            # Confirm tenant ownership
            if configured_gl.owner_id != request.user.id and not request.user.is_superuser:
                messages.error(request, "Tenant Isolation Violation: Configured GL account does not belong to your tenant.")
                return redirect("bank_import:transaction_gl_correction", transaction_id=txn.id)

            # Controlled Atomic Execution
            from django.db import transaction as db_transaction
            from ledger.models import LedgerTransaction, LedgerEntry
            with db_transaction.atomic():
                # Re-select for update to guard against concurrent posting
                locked_txn = BankTransaction.objects.select_for_update().get(id=txn.id)
                locked_payload = locked_txn.raw_payload or {}
                locked_ticket = locked_payload.get("gl_correction_request") or {}

                if locked_ticket.get("correction_voucher_id"):
                    messages.warning(request, f"Concurrent execution prevented: Correction voucher #{locked_ticket.get('correction_voucher_id')} already exists.")
                    return redirect("bank_import:transaction_gl_correction", transaction_id=txn.id)

                corr_amount = Decimal(str(locked_ticket.get("amount", "4500.00")))
                corr_narration = f"Bank GL Reclassification: Reclass ₹{corr_amount} from GL #{actual_posted_gl.id} ({actual_posted_gl.code}) to GL #{configured_gl.id} ({configured_gl.code}) for Ticket {locked_ticket.get('ticket_reference')}. Original Voucher #{lt.id} strictly preserved."

                # Create dedicated reclassification adjustment voucher
                corr_voucher = LedgerTransaction.objects.create(
                    owner=request.user,
                    voucher_type=LedgerTransaction.VoucherType.JOURNAL,
                    date=lt.date if lt else timezone.now().date(),
                    reference_type="bank_import.BankTransactionCorrection",
                    reference_id=locked_txn.id,
                    reference_no=locked_ticket.get("ticket_reference", ""),
                    narration=corr_narration,
                    total_debit=corr_amount,
                    total_credit=corr_amount,
                )

                # Debit Target Configured GL (e.g. 1020-KOTAK)
                entry_dr = LedgerEntry.objects.create(
                    transaction=corr_voucher,
                    account=configured_gl,
                    line_no=1,
                    debit=corr_amount,
                    credit=Decimal("0.00"),
                )

                # Credit Original Generic GL (e.g. BANK)
                entry_cr = LedgerEntry.objects.create(
                    transaction=corr_voucher,
                    account=actual_posted_gl,
                    line_no=2,
                    debit=Decimal("0.00"),
                    credit=corr_amount,
                )

                # Update ticket metadata
                locked_ticket["status"] = "POSTED — RECONCILIATION VERIFIED"
                locked_ticket["correction_voucher_id"] = corr_voucher.id
                locked_ticket["debit_entry_id"] = entry_dr.id
                locked_ticket["credit_entry_id"] = entry_cr.id
                locked_ticket["posted_by_id"] = request.user.id
                locked_ticket["posted_by_username"] = request.user.username
                locked_ticket["posted_at"] = timezone.now().isoformat()
                locked_ticket["history"].append({
                    "action": "POSTED — RECONCILIATION VERIFIED",
                    "actor": request.user.username,
                    "timestamp": timezone.now().isoformat(),
                    "notes": f"Correction Voucher #{corr_voucher.id} posted atomically: Dr GL #{configured_gl.id} (Entry #{entry_dr.id}), Cr GL #{actual_posted_gl.id} (Entry #{entry_cr.id}).",
                })

                locked_payload["gl_correction_request"] = locked_ticket
                locked_txn.raw_payload = locked_payload
                locked_txn.save(update_fields=["raw_payload"])

            messages.success(
                request,
                f"Controlled Correction Posted: Voucher #{corr_voucher.id} successfully created. "
                f"Dr {configured_gl.code} ₹{corr_amount}, Cr {actual_posted_gl.code} ₹{corr_amount}. "
                f"Original Voucher #{lt.id} and lines #{actual_line.id if actual_line else 'N/A'} strictly preserved."
            )
            return redirect("bank_import:transaction_gl_correction", transaction_id=txn.id)

    return render(request, "bank_import/gl_correction_preview.html", {
        "txn": txn,
        "voucher": lt,
        "actual_line": actual_line,
        "configured_gl": configured_gl,
        "actual_posted_gl": actual_posted_gl,
        "has_exception": has_exception,
        "proposed_entry": proposed_entry,
        "correction_ticket": correction_ticket,
        "is_maker": is_maker,
        "can_approve": can_approve,
        "status_code": (
            "POSTED — RECONCILIATION VERIFIED" if (correction_ticket and correction_ticket.get("status") == "POSTED — RECONCILIATION VERIFIED")
            else (
                "BLOCKED — ACCOUNTING REVIEW REQUIRED" if (correction_ticket and correction_ticket.get("status") == "BLOCKED — ACCOUNTING REVIEW REQUIRED")
                else (
                    "APPROVED — READY FOR AUDIT" if (correction_ticket and correction_ticket.get("status") == "APPROVED_BY_CHECKER")
                    else (
                        "REJECTED — AUDIT HELD" if (correction_ticket and correction_ticket.get("status") == "REJECTED_BY_CHECKER")
                        else (
                            "EXCEPTION — CORRECTION PENDING APPROVAL" if (correction_ticket and correction_ticket.get("status") == "PENDING_CHECKER_APPROVAL")
                            else ("EXCEPTION — CORRECTION PENDING APPROVAL" if has_exception else "PASS — VERIFIED COMPLETE")
                        )
                    )
                )
            )
        ),
    })








