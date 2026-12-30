import csv
import io
from decimal import Decimal
from django.http import HttpResponse


def csv_safe(val):
    """Neutralize CSV formula injection (=, +, -, @) even after leading whitespace/control chars."""
    if val is None:
        return ""
    s = str(val)
    stripped = s.lstrip(" \t\r\n")
    if stripped and stripped[0] in ("=", "+", "-", "@"):
        return "'" + s
    return s


def build_csv_response(filename, headers, rows):
    """Return a UTF-8 CSV HttpResponse with formula-injection protection."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    for row in rows:
        writer.writerow([csv_safe(cell) for cell in row])
    resp = HttpResponse(buf.getvalue().encode("utf-8"), content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="{filename}"'
    return resp


def compute_invoice_payment_status(invoice):
    """Authoritative payment status calculation from non-deleted Payment records."""
    from django.db.models import Sum
    from commerce.models import Payment

    payable = Decimal(str(getattr(invoice, "amount", None) or "0.00")).quantize(Decimal("0.01"))
    paid = (
        Payment.objects.filter(invoice=invoice, is_deleted=False)
        .aggregate(s=Sum("amount"))["s"]
        or Decimal("0.00")
    )
    paid = Decimal(str(paid)).quantize(Decimal("0.01"))
    outstanding = max(Decimal("0.00"), payable - paid).quantize(Decimal("0.01"))

    if payable <= Decimal("0.00") or paid >= payable:
        return {
            "label": "PAID",
            "color": "#15803d",
            "bg": "#dcfce7",
            "paid": paid,
            "payable": payable,
            "outstanding": outstanding,
        }
    if paid > Decimal("0.00"):
        return {
            "label": "PARTIAL PAID",
            "color": "#b45309",
            "bg": "#fef3c7",
            "paid": paid,
            "payable": payable,
            "outstanding": outstanding,
        }
    return {
        "label": "UNPAID",
        "sublabel": "PAYMENT DUE",
        "color": "#b91c1c",
        "bg": "#fee2e2",
        "paid": paid,
        "payable": payable,
        "outstanding": outstanding,
    }


def render_payment_stamp_svg(st):
    """Render a print-safe circular rubber-stamp SVG with diagonal ribbon and supporting text."""
    color = st["color"]
    label = st["label"]
    sublabel = st.get("sublabel") or ("THANK YOU" if label == "PAID" else ("PART PAYMENT" if label == "PARTIAL PAID" else "PAYMENT DUE"))
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="110" height="110" viewBox="0 0 120 120">'
        f'<circle cx="60" cy="60" r="54" fill="none" stroke="{color}" stroke-width="3" stroke-dasharray="4 2"/>'
        f'<circle cx="60" cy="60" r="46" fill="none" stroke="{color}" stroke-width="1.5"/>'
        f'<g transform="rotate(-18 60 60)">'
        f'<rect x="6" y="45" width="108" height="30" fill="#ffffff" stroke="{color}" stroke-width="2"/>'
        f'<text x="60" y="65" text-anchor="middle" font-family="Helvetica,Arial,sans-serif" font-size="13" font-weight="bold" fill="{color}">{label}</text>'
        f'</g>'
        f'<text x="60" y="96" text-anchor="middle" font-family="Helvetica,Arial,sans-serif" font-size="8" font-weight="bold" fill="{color}">{sublabel}</text>'
        f'</svg>'
    )


def build_xlsx_response(filename, sheets):
    """
    Build a multi-sheet XLSX HttpResponse using openpyxl.
    `sheets` is a list of (sheet_title, headers, rows) tuples.
    Preserves numeric (int/float/Decimal) and date cell types.
    """
    import openpyxl
    from openpyxl.utils import get_column_letter

    wb = openpyxl.Workbook()
    default_ws = wb.active
    first = True

    for title, headers, rows in sheets:
        ws = default_ws if first else wb.create_sheet(title=title[:31])
        if first:
            ws.title = title[:31]
            first = False

        ws.append(list(headers))
        ws.freeze_panes = "A2"

        for row in rows:
            clean_row = []
            for cell in row:
                if isinstance(cell, Decimal):
                    clean_row.append(float(cell))
                elif isinstance(cell, (int, float)):
                    clean_row.append(cell)
                else:
                    clean_row.append(csv_safe(cell) if isinstance(cell, str) else cell)
            ws.append(clean_row)

        if headers:
            last_col = get_column_letter(len(headers))
            ws.auto_filter.ref = f"A1:{last_col}{max(1, len(rows) + 1)}"
            for idx, h in enumerate(headers, start=1):
                ws.column_dimensions[get_column_letter(idx)].width = max(14, len(str(h)) + 4)

    buf = io.BytesIO()
    wb.save(buf)
    resp = HttpResponse(
        buf.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    resp["Content-Disposition"] = f'attachment; filename="{filename}"'
    return resp


def compute_invoice_payment_status(invoice):
    """Authoritative payment status calculation from non-deleted Payment records."""
    from django.db.models import Sum
    from commerce.models import Payment

    payable = Decimal(str(getattr(invoice, "amount", None) or "0.00")).quantize(Decimal("0.01"))
    paid = (
        Payment.objects.filter(invoice=invoice, is_deleted=False)
        .aggregate(s=Sum("amount"))["s"]
        or Decimal("0.00")
    )
    paid = Decimal(str(paid)).quantize(Decimal("0.01"))
    outstanding = max(Decimal("0.00"), payable - paid).quantize(Decimal("0.01"))

    if payable <= Decimal("0.00") or paid >= payable:
        return {
            "label": "PAID",
            "color": "#15803d",
            "bg": "#dcfce7",
            "paid": paid,
            "payable": payable,
            "outstanding": outstanding,
        }
    if paid > Decimal("0.00"):
        return {
            "label": "PARTIAL PAID",
            "color": "#b45309",
            "bg": "#fef3c7",
            "paid": paid,
            "payable": payable,
            "outstanding": outstanding,
        }
    return {
        "label": "UNPAID",
        "sublabel": "PAYMENT DUE",
        "color": "#b91c1c",
        "bg": "#fee2e2",
        "paid": paid,
        "payable": payable,
        "outstanding": outstanding,
    }


def render_payment_stamp_svg(st):
    """Render a print-safe circular rubber-stamp SVG with diagonal ribbon and supporting text."""
    color = st["color"]
    label = st["label"]
    sublabel = st.get("sublabel") or ("THANK YOU" if label == "PAID" else ("PART PAYMENT" if label == "PARTIAL PAID" else "PAYMENT DUE"))
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="110" height="110" viewBox="0 0 120 120">'
        f'<circle cx="60" cy="60" r="54" fill="none" stroke="{color}" stroke-width="3" stroke-dasharray="4 2"/>'
        f'<circle cx="60" cy="60" r="46" fill="none" stroke="{color}" stroke-width="1.5"/>'
        f'<g transform="rotate(-18 60 60)">'
        f'<rect x="6" y="45" width="108" height="30" fill="#ffffff" stroke="{color}" stroke-width="2"/>'
        f'<text x="60" y="65" text-anchor="middle" font-family="Helvetica,Arial,sans-serif" font-size="13" font-weight="bold" fill="{color}">{label}</text>'
        f'</g>'
        f'<text x="60" y="96" text-anchor="middle" font-family="Helvetica,Arial,sans-serif" font-size="8" font-weight="bold" fill="{color}">{sublabel}</text>'
        f'</svg>'
    )
