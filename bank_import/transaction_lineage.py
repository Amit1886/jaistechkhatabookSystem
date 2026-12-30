from decimal import Decimal
from typing import Any, Dict, List, Optional
from django.db.models import Q
from django.urls import reverse

from bank_import.models import BankTransaction, BankImportLog
from ledger.models import LedgerTransaction, LedgerEntry
from commerce.models import Invoice, Order, Payment, Quotation, SalesVoucher
from accounts.models import Expense
from khataapp.models import Transaction as KhataTransaction


class TransactionLineageService:
    """
    Universal Source-to-Ledger Financial Lineage Service (Steps 73.15 & 73.16).
    Resolves end-to-end audit links across:
    Commercial Source (Quotation / Order / SalesVoucher)
    -> Commercial Settlement (Invoice / Payment / Expense / KhataTransaction)
    -> Banking & Import Batch (BankTransaction / BankConnection / BankAccount)
    -> Reconciliation Bridge (BRS Match / Confidence)
    -> General Ledger (LedgerTransaction / LedgerEntry / Journal Lines)
    -> Chronological Financial Activity Timeline.
    """

    @classmethod
    def get_bank_transaction_lineage(cls, txn: BankTransaction, user) -> Dict[str, Any]:
        """
        Builds complete financial lineage for a specific BankTransaction.
        """
        result = {
            "bank_transaction": {
                "id": txn.id,
                "amount": txn.amount,
                "currency": txn.currency,
                "transaction_type": txn.transaction_type,
                "transaction_date": txn.transaction_date,
                "value_date": txn.value_date or txn.transaction_date,
                "reference_number": txn.reference_number,
                "description": txn.description,
                "running_balance": txn.running_balance,
                "reconciliation_status": txn.reconciliation_status,
                "reconciliation_notes": txn.reconciliation_notes,
                "reconciled_at": txn.reconciled_at,
                "bank_name": txn.account.connection.bank.name if txn.account and txn.account.connection and txn.account.connection.bank else "Unknown Bank",
                "account_number_masked": txn.account.account_number_masked if txn.account else "N/A",
                "account_id": txn.account_id,
            },
            "import_batch": None,
            "reconciliation": {
                "status": txn.reconciliation_status,
                "is_matched": txn.reconciliation_status == BankTransaction.ReconciliationStatus.MATCHED,
                "confidence": txn.matching_confidence,
                "notes": txn.reconciliation_notes,
                "reconciled_at": txn.reconciled_at,
            },
            "ledger_transaction": None,
            "journal_entries": [],
            "source_documents": [],
            "timeline": [],
        }

        # 1. Statement Import Batch
        batch_id = txn.raw_payload.get("import_batch_id")
        if batch_id:
            batch = BankImportLog.objects.filter(id=batch_id).first()
            if batch:
                batch_filename = (batch.file.name.split("/")[-1] if batch.file else None) or getattr(batch, "filename", None) or f"Batch #{batch.id}"
                result["import_batch"] = {
                    "id": batch.id,
                    "filename": batch_filename,
                    "imported_at": batch.created_at,
                    "status": batch.status,
                    "url": reverse("bank_import:batch_detail", args=[batch.id]) if "bank_import:batch_detail" in [p.name for p in []] else f"/automation/bank-import/batches/{batch.id}/",
                }
                result["timeline"].append({
                    "timestamp": batch.created_at,
                    "title": f"Statement Batch #{batch.id} Ingested",
                    "description": f"File '{batch_filename}' imported into bank ledger.",
                    "badge": "INGESTION",
                    "badge_class": "bg-info",
                })

        # Add transaction discovery event
        result["timeline"].append({
            "timestamp": txn.created_at,
            "title": f"Bank Transaction #{txn.id} Discovered",
            "description": f"Statement row parsed: {txn.description[:80]} ({txn.transaction_type.upper()} ₹{txn.amount}).",
            "badge": "DISCOVERY",
            "badge_class": "bg-primary",
        })

        # 2. Accounting Postings (LedgerTransaction and Entries)
        ledger_txn = None
        # Check matched_ledger_entry first
        if txn.matched_ledger_entry_id and txn.matched_ledger_entry:
            ledger_txn = txn.matched_ledger_entry.transaction
        elif txn.id:
            # Check by reference_type & reference_id
            ledger_txn = LedgerTransaction.objects.filter(
                reference_type__in=["bank_import.BankTransaction", "BankTransaction"],
                reference_id=txn.id
            ).first()

        if ledger_txn:
            entries = LedgerEntry.objects.filter(transaction=ledger_txn).select_related("account", "party")
            result["ledger_transaction"] = {
                "id": ledger_txn.id,
                "voucher_type": ledger_txn.voucher_type,
                "date": ledger_txn.date,
                "total_debit": ledger_txn.total_debit,
                "total_credit": ledger_txn.total_credit,
                "narration": ledger_txn.narration,
                "url": f"{reverse('ledger:receipt')}?reference_type=ledger.LedgerTransaction&reference_id={ledger_txn.id}",
            }
            for e in entries:
                result["journal_entries"].append({
                    "id": e.id,
                    "line_no": e.line_no,
                    "account_name": e.account.name if e.account else "N/A",
                    "account_code": e.account.code if e.account else "",
                    "debit": e.debit,
                    "credit": e.credit,
                    "description": e.description,
                    "party_name": e.party.name if e.party else None,
                })

            result["timeline"].append({
                "timestamp": ledger_txn.created_at,
                "title": f"Ledger Transaction #{ledger_txn.id} Posted",
                "description": f"Voucher type '{ledger_txn.voucher_type.upper()}' balanced at ₹{ledger_txn.total_debit}.",
                "badge": "GL_POSTING",
                "badge_class": "bg-success",
            })

        # 3. Linked Business Documents (Invoices, Orders, Payments, Expenses)
        # Check direct foreign keys on BankTransaction
        if txn.matched_invoice_id and txn.matched_invoice:
            inv = txn.matched_invoice
            result["source_documents"].append({
                "type": "Invoice",
                "id": inv.id,
                "reference": inv.number or f"INV-{inv.id}",
                "amount": inv.amount,
                "status": inv.status,
                "party": inv.order.party.name if (inv.order and inv.order.party) else None,
                "date": inv.created_at,
                "url": reverse("commerce:invoice_view", args=[inv.id]),
            })

        if txn.matched_payment_id and txn.matched_payment:
            pay = txn.matched_payment
            result["source_documents"].append({
                "type": "Payment",
                "id": pay.id,
                "reference": pay.reference or f"PAY-{pay.id}",
                "amount": pay.amount,
                "status": "Recorded",
                "party": pay.invoice.order.party.name if (pay.invoice and pay.invoice.order and pay.invoice.order.party) else None,
                "date": pay.created_at,
                "url": reverse("commerce:payment_view", args=[pay.id]),
            })

        if txn.matched_expense_id and txn.matched_expense:
            exp = txn.matched_expense
            result["source_documents"].append({
                "type": "Expense",
                "id": exp.id,
                "reference": exp.expense_number or f"EXP-{exp.id}",
                "amount": exp.amount_paid,
                "status": exp.approval_status,
                "party": exp.vendor_name,
                "date": exp.expense_date,
                "url": reverse("accounts:expense_detail", args=[exp.id]),
            })

        # Also inspect LedgerTransaction originating reference for Khata Transactions
        if ledger_txn and ledger_txn.reference_type == "khataapp.Transaction" and ledger_txn.reference_id:
            kt = KhataTransaction.objects.filter(id=ledger_txn.reference_id).select_related("party").first()
            if kt:
                result["source_documents"].append({
                    "type": "Khata Party Entry",
                    "id": kt.id,
                    "reference": kt.receipt or f"TXN-{kt.id}",
                    "amount": kt.amount,
                    "status": "Ledger Confirmed",
                    "party": kt.party.name if kt.party else None,
                    "date": kt.date,
                    "url": reverse("khataapp:party_view", args=[kt.party.id]) if kt.party else reverse("reports:day_book"),
                })

        # Also search for linked payments by reference_number / UTR match
        if txn.reference_number:
            matching_payments = Payment.objects.filter(
                reference__icontains=txn.reference_number,
                is_deleted=False
            ).select_related("invoice", "invoice__order", "invoice__order__party")
            for mp in matching_payments:
                if not any(d["id"] == mp.id and d["type"] == "Payment" for d in result["source_documents"]):
                    result["source_documents"].append({
                        "type": "Payment",
                        "id": mp.id,
                        "reference": mp.reference or f"PAY-{mp.id}",
                        "amount": mp.amount,
                        "status": "Verified Reference Link",
                        "party": mp.invoice.order.party.name if (mp.invoice and mp.invoice.order and mp.invoice.order.party) else None,
                        "date": mp.created_at,
                        "url": reverse("commerce:payment_view", args=[mp.id]),
                    })

        # Add Reconciliation event to timeline if reconciled
        if txn.reconciliation_status == BankTransaction.ReconciliationStatus.MATCHED:
            result["timeline"].append({
                "timestamp": txn.reconciled_at or txn.created_at,
                "title": "Reconciliation Approved & Cleared",
                "description": txn.reconciliation_notes or "Transaction matched and confirmed in BRS.",
                "badge": "RECONCILED",
                "badge_class": "bg-success",
            })

        # Sort timeline chronologically
        result["timeline"] = sorted(result["timeline"], key=lambda x: str(x.get("timestamp") or ""))
        return result

    @classmethod
    def get_reverse_lineage_for_invoice(cls, invoice_id: int, user) -> Dict[str, Any]:
        """
        Reverse lineage: Invoice -> Payments -> BankTransactions -> LedgerTransactions
        """
        invoice = Invoice.objects.filter(id=invoice_id).select_related("order", "order__party").first()
        if not invoice:
            return {"found": False}

        payments = Payment.objects.filter(invoice=invoice, is_deleted=False)
        bank_txns = BankTransaction.objects.filter(
            Q(matched_invoice=invoice) | Q(matched_payment__in=payments)
        ).select_related("account", "account__connection", "account__connection__bank")

        # Also find ledger transactions for this invoice
        ledger_txns = LedgerTransaction.objects.filter(
            reference_type__in=["commerce.Invoice", "Invoice"],
            reference_id=invoice.id
        ).prefetch_related("entries", "entries__account")

        return {
            "found": True,
            "invoice": invoice,
            "payments": payments,
            "bank_transactions": bank_txns,
            "ledger_transactions": ledger_txns,
        }

    @classmethod
    def get_reverse_lineage_for_payment(cls, payment_id: int, user) -> Dict[str, Any]:
        """
        Reverse lineage: Payment -> Invoice -> BankTransactions -> LedgerTransactions
        """
        payment = Payment.objects.filter(id=payment_id).select_related("invoice", "invoice__order", "invoice__order__party").first()
        if not payment:
            return {"found": False}

        bank_txns = BankTransaction.objects.filter(
            Q(matched_payment=payment) | (Q(reference_number=payment.reference) if payment.reference else Q(pk=None))
        ).select_related("account", "account__connection", "account__connection__bank")

        ledger_txns = LedgerTransaction.objects.filter(
            reference_type__in=["commerce.Payment", "Payment"],
            reference_id=payment.id
        ).prefetch_related("entries", "entries__account")

        return {
            "found": True,
            "payment": payment,
            "invoice": payment.invoice,
            "bank_transactions": bank_txns,
            "ledger_transactions": ledger_txns,
        }

    @classmethod
    def get_reverse_lineage_for_expense(cls, expense_id: int, user) -> Dict[str, Any]:
        """
        Reverse lineage: Expense -> BankTransactions -> LedgerTransactions
        """
        expense = Expense.objects.filter(id=expense_id).select_related("category").first()
        if not expense:
            return {"found": False}

        bank_txns = BankTransaction.objects.filter(
            matched_expense=expense
        ).select_related("account", "account__connection", "account__connection__bank")

        ledger_txns = LedgerTransaction.objects.filter(
            reference_type__in=["accounts.Expense", "Expense"],
            reference_id=expense.id
        ).prefetch_related("entries", "entries__account")

        return {
            "found": True,
            "expense": expense,
            "bank_transactions": bank_txns,
            "ledger_transactions": ledger_txns,
        }

    @classmethod
    def get_lineage_for_order(cls, order_id: int, user) -> Dict[str, Any]:
        """
        Forward lineage: Order -> Invoices -> Payments -> BankTransactions -> LedgerTransactions
        Also links connected Quotations and SalesVouchers.
        """
        order = Order.objects.filter(id=order_id).select_related("party", "warehouse", "quotation").first()
        if not order:
            return {"found": False}

        # Quotation (source)
        quotations = []
        if order.quotation:
            quotations.append(order.quotation)
        quotations.extend(list(Quotation.objects.filter(converted_order=order)))

        # Invoices (commercial settlement)
        invoices = []
        if hasattr(order, "invoices"):
            invoices = list(order.invoices.all())
        elif hasattr(order, "invoice") and order.invoice:
            invoices = [order.invoice]

        # Sales vouchers
        sales_vouchers = list(order.salesvoucher_set.all())

        # Payments for these invoices
        payments = Payment.objects.filter(invoice__in=invoices, is_deleted=False) if invoices else []

        # Bank Transactions
        bank_txns = BankTransaction.objects.filter(
            Q(matched_invoice__in=invoices) | Q(matched_payment__in=payments)
        ).select_related("account", "account__connection", "account__connection__bank") if (invoices or payments) else []

        # Ledger Transactions for Order / Invoices / Payments
        ledger_txns = LedgerTransaction.objects.filter(
            (Q(reference_type__in=["commerce.Invoice", "Invoice"], reference_id__in=[i.id for i in invoices])) |
            (Q(reference_type__in=["commerce.Payment", "Payment"], reference_id__in=[p.id for p in payments])) |
            (Q(reference_type__in=["commerce.Order", "Order"], reference_id=order.id))
        ).prefetch_related("entries", "entries__account").distinct()

        # Build chronological timeline
        timeline = []
        for q in quotations:
            timeline.append({
                "timestamp": q.created_at if hasattr(q, "created_at") else q.date,
                "title": f"Quotation #{q.quotation_number or q.id} Generated",
                "description": f"Quotation for {q.party.name if q.party else 'Customer'} (₹{q.total_amount}).",
                "badge": "SOURCE",
                "badge_class": "bg-secondary",
            })

        timeline.append({
            "timestamp": order.created_at,
            "title": f"Order #{order.id} Placed",
            "description": f"{order.order_type.upper()} order for {order.party.name if order.party else 'Party'} (Status: {order.status}).",
            "badge": "ORDER",
            "badge_class": "bg-primary",
        })

        for inv in invoices:
            timeline.append({
                "timestamp": inv.created_at,
                "title": f"Invoice {inv.number} Issued",
                "description": f"Invoice amount ₹{inv.amount} (Status: {inv.status}).",
                "badge": "INVOICE",
                "badge_class": "bg-info",
            })

        for p in payments:
            timeline.append({
                "timestamp": p.created_at,
                "title": f"Payment #{p.id} Received",
                "description": f"Payment ₹{p.amount} via {p.method or 'Default'} (Ref: {p.reference or 'N/A'}).",
                "badge": "PAYMENT",
                "badge_class": "bg-success",
            })

        for bt in bank_txns:
            timeline.append({
                "timestamp": bt.transaction_date,
                "title": f"Bank Transaction #{bt.id} Cleared",
                "description": f"{bt.transaction_type.upper()} ₹{bt.amount} ({bt.account.connection.bank.name if bt.account else 'Bank'}).",
                "badge": "BANK",
                "badge_class": "bg-dark",
            })

        timeline = sorted(timeline, key=lambda x: str(x.get("timestamp") or ""))

        return {
            "found": True,
            "order": order,
            "quotations": quotations,
            "invoices": invoices,
            "sales_vouchers": sales_vouchers,
            "payments": payments,
            "bank_transactions": bank_txns,
            "ledger_transactions": ledger_txns,
            "timeline": timeline,
        }

    @classmethod
    def get_lineage_for_quotation(cls, quotation_id: int, user) -> Dict[str, Any]:
        """
        Forward lineage: Quotation -> Converted Order -> Invoices -> Payments -> Bank -> Ledger
        """
        quotation = Quotation.objects.filter(id=quotation_id).select_related("party", "warehouse", "converted_order").first()
        if not quotation:
            return {"found": False}

        order = quotation.converted_order
        if not order:
            order = Order.objects.filter(quotation=quotation).first()

        order_lineage = cls.get_lineage_for_order(order.id, user) if order else {"found": False}

        timeline = [{
            "timestamp": quotation.created_at if hasattr(quotation, "created_at") else quotation.date,
            "title": f"Quotation #{quotation.quotation_number or quotation.id} Created",
            "description": f"Total quote ₹{quotation.total_amount} (Status: {quotation.status}).",
            "badge": "QUOTATION",
            "badge_class": "bg-secondary",
        }]
        if order_lineage.get("found"):
            timeline.extend(order_lineage.get("timeline", []))

        timeline = sorted(timeline, key=lambda x: str(x.get("timestamp") or ""))

        return {
            "found": True,
            "quotation": quotation,
            "order": order,
            "order_lineage": order_lineage,
            "timeline": timeline,
        }

    @classmethod
    def get_lineage_for_sales_voucher(cls, invoice_no: str, user) -> Dict[str, Any]:
        """
        Lineage for SalesVoucher: SalesVoucher -> Order -> Invoice -> Payments -> Bank -> Ledger
        """
        sv = SalesVoucher.objects.filter(invoice_no=invoice_no).select_related("order", "party").first()
        if not sv:
            return {"found": False}

        order = sv.order
        order_lineage = cls.get_lineage_for_order(order.id, user) if order else {"found": False}

        return {
            "found": True,
            "sales_voucher": sv,
            "order": order,
            "order_lineage": order_lineage,
        }

    @classmethod
    def get_lineage_for_ledger_transaction(cls, transaction_id: int, user) -> Dict[str, Any]:
        """
        Reverse lineage from an accounting LedgerTransaction to its originating document
        and connected bank transactions.
        """
        lt = LedgerTransaction.objects.filter(id=transaction_id).prefetch_related("entries", "entries__account").first()
        if not lt:
            return {"found": False}

        source_doc = None
        doc_type = None
        doc_url = None
        bank_txns = []

        ref_type = lt.reference_type or ""
        ref_id = lt.reference_id

        # Also find any BankTransaction that matched directly to this LedgerTransaction or its journal entries
        bt_matches = list(BankTransaction.objects.filter(
            Q(matched_ledger_entry__transaction=lt) |
            (Q(matched_ledger_entry__isnull=False) & Q(matched_ledger_entry_id__in=[e.id for e in lt.entries.all()]))
        ).select_related("account", "account__connection", "account__connection__bank"))
        for btm in bt_matches:
            if btm not in bank_txns:
                bank_txns.append(btm)

        if "BankTransaction" in ref_type and ref_id:
            bt = BankTransaction.objects.filter(id=ref_id).select_related("account", "account__connection", "account__connection__bank").first()
            if bt:
                source_doc = bt
                doc_type = "Bank Transaction"
                doc_url = reverse("bank_import:transaction_lineage", args=[bt.id])
                bank_txns = [bt]

        elif "Invoice" in ref_type and ref_id:
            inv = Invoice.objects.filter(id=ref_id).select_related("order", "order__party").first()
            if inv:
                source_doc = inv
                doc_type = "Invoice"
                doc_url = reverse("commerce:invoice_view", args=[inv.id])
                payments = Payment.objects.filter(invoice=inv, is_deleted=False)
                bank_txns = list(BankTransaction.objects.filter(Q(matched_invoice=inv) | Q(matched_payment__in=payments)))

        elif "Payment" in ref_type and ref_id:
            pay = Payment.objects.filter(id=ref_id).select_related("invoice", "invoice__order").first()
            if pay:
                source_doc = pay
                doc_type = "Payment"
                doc_url = reverse("commerce:payment_view", args=[pay.id])
                bank_txns = list(BankTransaction.objects.filter(
                    Q(matched_payment=pay) | (Q(reference_number=pay.reference) if pay.reference else Q(pk=None))
                ))

        elif "Expense" in ref_type and ref_id:
            exp = Expense.objects.filter(id=ref_id).first()
            if exp:
                source_doc = exp
                doc_type = "Expense"
                doc_url = reverse("accounts:expense_view", args=[exp.id])
                bank_txns = list(BankTransaction.objects.filter(matched_expense=exp))

        elif "khataapp.Transaction" in ref_type and ref_id:
            kt = KhataTransaction.objects.filter(id=ref_id).select_related("party", "order", "invoice", "payment").first()
            if kt:
                source_doc = kt
                doc_type = "Khata Party Transaction"
                doc_url = reverse("khataapp:party_view", args=[kt.party.id]) if kt.party else None

        return {
            "found": True,
            "ledger_transaction": lt,
            "source_doc": source_doc,
            "doc_type": doc_type,
            "doc_url": doc_url,
            "bank_transactions": bank_txns,
        }

    @classmethod
    def get_source_document_lineage(cls, doc_type: str, doc_id: int, user) -> Dict[str, Any]:
        """
        Universal wrapper for reverse/source document lineage resolution.
        """
        if "LedgerTransaction" in doc_type:
            lt_lin = cls.get_lineage_for_ledger_transaction(doc_id, user)
            # Normalize bank_transactions format if needed
            bts = []
            for b in lt_lin.get("bank_transactions", []):
                bts.append({
                    "id": b.id,
                    "reference_number": b.reference_number,
                    "amount": b.amount,
                    "status": b.reconciliation_status,
                })
            return {
                "ledger_transaction": lt_lin.get("ledger_transaction"),
                "bank_transactions": bts,
                "source_doc": lt_lin.get("source_doc"),
                "timeline": [],
            }
        elif "Invoice" in doc_type:
            return cls.get_reverse_lineage_for_invoice(doc_id, user)
        elif "Payment" in doc_type:
            return cls.get_reverse_lineage_for_payment(doc_id, user)
        elif "Expense" in doc_type:
            return cls.get_reverse_lineage_for_expense(doc_id, user)
        elif "Order" in doc_type:
            return cls.get_lineage_for_order(doc_id, user)
        elif "Quotation" in doc_type:
            return cls.get_lineage_for_quotation(doc_id, user)
        elif "SalesVoucher" in doc_type:
            return cls.get_lineage_for_sales_voucher(str(doc_id), user)
        return {"found": False}
