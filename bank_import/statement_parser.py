from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple


@dataclass(frozen=True)
class BankTxn:
    date: str
    description: str
    debit: Decimal
    credit: Decimal
    balance: Decimal | None = None
    reference: str = ""
    value_date: str = ""
    raw: dict[str, Any] | None = None


def _to_decimal(value: Any) -> Decimal:
    if isinstance(value, Decimal):
        return value
    if value is None:
        return Decimal("0.00")
    s = str(value).replace(",", "").replace("₹", "").replace("$", "").replace(" ", "").strip()
    if not s or s == "-" or s.lower() == "nil" or s.lower() == "null":
        return Decimal("0.00")
    # Handle brackets as negative (e.g. (500.00))
    if s.startswith("(") and s.endswith(")"):
        s = f"-{s[1:-1]}"
    try:
        return Decimal(s)
    except Exception:
        return Decimal("0.00")


def _parse_date(value: str) -> str:
    value = (value or "").strip()
    if not value or value == "-" or value.lower() == "nil":
        return ""
    # Try multiple standard and Indian banking formats
    date_formats = [
        "%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d/%m/%y", "%d-%m-%y",
        "%d-%b-%Y", "%d-%b-%y", "%d %b %Y", "%d %B %Y",
        "%m/%d/%Y", "%Y/%m/%d", "%d.%m.%Y", "%Y.%m.%d"
    ]
    for fmt in date_formats:
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except Exception:
            pass
    return value


def detect_delimiter(file_bytes: bytes, encoding: str = "utf-8") -> str:
    """
    Detects comma, semicolon, tab, or pipe delimiter safely.
    """
    try:
        sample = file_bytes[:2048].decode(encoding, errors="replace")
        sniffer = csv.Sniffer()
        dialect = sniffer.sniff(sample, delimiters=",;\t|")
        return dialect.delimiter
    except Exception:
        # Fallback inspection
        sample = file_bytes[:2048].decode(encoding, errors="replace")
        counts = {",": sample.count(","), ";": sample.count(";"), "\t": sample.count("\t"), "|": sample.count("|")}
        best = max(counts, key=counts.get)
        return best if counts[best] > 0 else ","


def parse_bank_statement_csv(
    file_bytes: bytes,
    *,
    encoding: str = "utf-8",
    column_mapping: Optional[Dict[str, str]] = None
) -> list[BankTxn]:
    """
    Parses CSV statements with robust support for:
    - Standard UTF-8, UTF-8 with BOM, Latin1/CP1252
    - Comma, semicolon, tab delimiters
    - Automatic column detection or custom user-supplied column_mapping
    - Separate Debit / Credit or Signed Amount column
    - Indian banking date notations
    """
    if encoding.lower() in {"utf-8", "utf8"} and file_bytes.startswith(b"\xef\xbb\xbf"):
        encoding = "utf-8-sig"
    
    text = ""
    try:
        text = file_bytes.decode(encoding)
    except UnicodeDecodeError:
        # Fallback to utf-8-sig, then latin-1
        try:
            text = file_bytes.decode("utf-8-sig")
        except Exception:
            text = file_bytes.decode("latin-1", errors="replace")

    delimiter = detect_delimiter(file_bytes, encoding)
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    txns: list[BankTxn] = []

    # Prepare lowercased mapping if provided
    custom_map = {k.lower(): v.lower().strip() for k, v in (column_mapping or {}).items()}

    for row in reader:
        if not row:
            continue
        keys = {str(k).lower().strip(): k for k in row.keys() if k is not None}

        # Resolve column names (custom mapping > heuristic detection)
        date_col = custom_map.get("date") or keys.get("date") or keys.get("txn date") or keys.get("transaction date") or keys.get("trans date")
        vdate_col = custom_map.get("value_date") or keys.get("value date") or keys.get("val date") or keys.get("value_date")
        desc_col = custom_map.get("description") or keys.get("description") or keys.get("narration") or keys.get("particulars") or keys.get("details") or keys.get("remarks")
        debit_col = (
            custom_map.get("debit")
            or keys.get("debit")
            or keys.get("debits")
            or keys.get("withdrawal")
            or keys.get("withdrawals")
            or keys.get("dr")
            or keys.get("dr amount")
            or keys.get("debit amount")
        )
        credit_col = (
            custom_map.get("credit")
            or keys.get("credit")
            or keys.get("credits")
            or keys.get("deposit")
            or keys.get("deposits")
            or keys.get("cr")
            or keys.get("cr amount")
            or keys.get("credit amount")
        )
        amount_col = custom_map.get("amount") or keys.get("amount") or keys.get("txn amount") or keys.get("net amount")
        type_col = custom_map.get("type") or keys.get("type") or keys.get("txn type") or keys.get("cr/dr")
        bal_col = custom_map.get("balance") or keys.get("balance") or keys.get("closing balance") or keys.get("running balance")
        ref_col = custom_map.get("reference") or keys.get("reference") or keys.get("ref") or keys.get("utr") or keys.get("cheque no") or keys.get("chq no") or keys.get("reference number") or keys.get("ref no") or keys.get("rrn")

        d = _parse_date(row.get(date_col, "") if date_col else "")
        vd = _parse_date(row.get(vdate_col, "") if vdate_col else "")
        desc = str(row.get(desc_col, "") if desc_col else "").strip()
        ref_val = str(row.get(ref_col, "") if ref_col else "").strip()

        debit = _to_decimal(row.get(debit_col, "") if debit_col else "")
        credit = _to_decimal(row.get(credit_col, "") if credit_col else "")

        # If separate debit/credit not found or both 0, check signed amount or type column
        if debit == 0 and credit == 0 and amount_col:
            amt = _to_decimal(row.get(amount_col, ""))
            t_val = str(row.get(type_col, "") if type_col else "").lower().strip()
            if "cr" in t_val or "credit" in t_val or "deposit" in t_val:
                credit = abs(amt)
            elif "dr" in t_val or "debit" in t_val or "withdrawal" in t_val:
                debit = abs(amt)
            else:
                if amt < 0:
                    debit = abs(amt)
                else:
                    credit = amt

        bal = None
        if bal_col:
            b_str = str(row.get(bal_col, "") or "").strip()
            if b_str:
                bal = _to_decimal(b_str)

        # Skip entirely empty rows
        if not d and not desc and debit == 0 and credit == 0:
            continue

        txns.append(BankTxn(
            date=d,
            description=desc,
            debit=debit,
            credit=credit,
            balance=bal,
            reference=ref_val,
            value_date=vd,
            raw=row
        ))
    return txns


def parse_bank_statement_xlsx(file_bytes: bytes) -> list[BankTxn]:
    """
    XLSX statement parser using openpyxl.
    """
    try:
        import openpyxl  # type: ignore
    except Exception as e:
        raise RuntimeError("XLSX parsing requires openpyxl installed.") from e

    wb = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return []

    # Find the header row (sometimes banks put metadata in first few rows)
    header_idx = 0
    for idx, r in enumerate(rows[:10]):
        row_str = " ".join([str(c or "").lower() for c in r])
        if "date" in row_str or "narration" in row_str or "particulars" in row_str or "description" in row_str:
            header_idx = idx
            break

    header = [str(c or "").strip() for c in rows[header_idx]]
    key_map = {h.lower(): idx for idx, h in enumerate(header) if h}

    def _col(*names: str) -> int | None:
        for n in names:
            if n.lower() in key_map:
                return key_map[n.lower()]
        return None

    date_i = _col("date", "txn date", "transaction date", "trans date")
    vdate_i = _col("value date", "val date", "value_date")
    desc_i = _col("description", "narration", "details", "particulars", "remarks")
    debit_i = _col("debit", "debits", "withdrawal", "withdrawals", "dr", "dr amount")
    credit_i = _col("credit", "credits", "deposit", "deposits", "cr", "cr amount")
    amount_i = _col("amount", "txn amount", "net amount")
    type_i = _col("type", "txn type", "cr/dr")
    bal_i = _col("balance", "closing balance", "running balance")
    ref_i = _col("reference", "ref", "utr", "cheque no", "chq no", "reference number", "ref no", "rrn")

    out: list[BankTxn] = []
    for r in rows[header_idx + 1:]:
        if not r or all(c is None for c in r):
            continue
        date_v = str(r[date_i] or "").strip() if date_i is not None and date_i < len(r) else ""
        vdate_v = str(r[vdate_i] or "").strip() if vdate_i is not None and vdate_i < len(r) else ""
        desc_v = str(r[desc_i] or "").strip() if desc_i is not None and desc_i < len(r) else ""
        ref_v = str(r[ref_i] or "").strip() if ref_i is not None and ref_i < len(r) else ""

        debit_v = _to_decimal(r[debit_i] if debit_i is not None and debit_i < len(r) else "")
        credit_v = _to_decimal(r[credit_i] if credit_i is not None and credit_i < len(r) else "")

        if debit_v == 0 and credit_v == 0 and amount_i is not None and amount_i < len(r):
            amt = _to_decimal(r[amount_i])
            t_val = str(r[type_i] if type_i is not None and type_i < len(r) else "").lower().strip()
            if "cr" in t_val or "credit" in t_val or "deposit" in t_val:
                credit_v = abs(amt)
            elif "dr" in t_val or "debit" in t_val or "withdrawal" in t_val:
                debit_v = abs(amt)
            else:
                if amt < 0:
                    debit_v = abs(amt)
                else:
                    credit_v = amt

        bal_v = None
        if bal_i is not None and bal_i < len(r) and r[bal_i] is not None:
            bal_v = _to_decimal(r[bal_i])

        parsed_d = _parse_date(date_v)
        parsed_vd = _parse_date(vdate_v)

        if not parsed_d and not desc_v and debit_v == 0 and credit_v == 0:
            continue

        out.append(BankTxn(
            date=parsed_d,
            description=desc_v,
            debit=debit_v,
            credit=credit_v,
            balance=bal_v,
            reference=ref_v,
            value_date=parsed_vd,
            raw={"row": [str(c) if c is not None else "" for c in r]},
        ))
    return out


def parse_bank_statement(file_obj, column_mapping: Optional[Dict[str, str]] = None) -> list[BankTxn]:
    """
    Unified entrypoint dispatching by filename extension.
    """
    name = str(getattr(file_obj, "name", "") or "").lower()
    if hasattr(file_obj, "seek"):
        file_obj.seek(0)
    file_bytes = file_obj.read() if hasattr(file_obj, "read") else b""
    if hasattr(file_obj, "seek"):
        file_obj.seek(0)

    if name.endswith(".xlsx"):
        return parse_bank_statement_xlsx(file_bytes)
    return parse_bank_statement_csv(file_bytes, column_mapping=column_mapping)
