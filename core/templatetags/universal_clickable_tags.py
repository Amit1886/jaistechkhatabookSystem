"""
Universal Clickable Content Template Tags (Step 73.37).
Provides filters and tags to render consistent, accessible, button-like interactive data elements.
Every field links to its complete detail page, modal, or Transaction 360 view.
"""
from django import template
from django.urls import reverse, NoReverseMatch
from django.utils.html import format_html, escape
from django.utils.safestring import mark_safe

register = template.Library()


@register.simple_tag
def clickable_badge(label, url=None, icon=None, badge_class="btn-brand-outline", modal_ref=None, ref_type="bank_transaction", ref_id=None, extra_class=""):
    """
    Renders a clickable button-like badge with clear visual cues, icon, and hover states.
    If modal_ref is provided, clicking triggers the Credit/Debit Source Explanation Drawer.
    """
    icon_html = f'<i class="bi {escape(icon)} me-1"></i>' if icon else ""
    safe_label = escape(str(label) if label is not None else "—")

    # If ref_id provided, wire to universal source drawer
    if ref_id is not None:
        return format_html(
            '<a href="{}" class="btn btn-sm {} {} clickable-data-cell" data-bs-toggle="tooltip" data-ref-type="{}" data-ref-id="{}" title="Click to view full details">'
            '{}{}</a>',
            url or f"/transactions/{ref_id}/360/?type={ref_type}",
            badge_class,
            extra_class,
            ref_type,
            ref_id,
            mark_safe(icon_html),
            safe_label
        )

    if url:
        return format_html(
            '<a href="{}" class="btn btn-sm {} {} clickable-data-cell" title="Click to view record">'
            '{}{}</a>',
            url,
            badge_class,
            extra_class,
            mark_safe(icon_html),
            safe_label
        )

    return format_html(
        '<span class="badge bg-light text-muted border {}">{}{}</span>',
        extra_class,
        mark_safe(icon_html),
        safe_label
    )


@register.simple_tag
def clickable_direction(direction, amount, ref_id, ref_type="bank_transaction"):
    """
    Renders clickable CREDIT or DEBIT badges that open the Credit/Debit Source Explanation Drawer.
    """
    dir_str = str(direction).lower().strip()
    if dir_str == "credit":
        css = "btn-outline-success"
        icon = "bi-arrow-down-left"
        text = f"+₹{amount:,.2f}" if isinstance(amount, (int, float)) else f"+₹{amount}"
    elif dir_str == "debit":
        css = "btn-outline-danger"
        icon = "bi-arrow-up-right"
        text = f"-₹{amount:,.2f}" if isinstance(amount, (int, float)) else f"-₹{amount}"
    else:
        css = "btn-outline-secondary"
        icon = "bi-arrow-left-right"
        text = f"₹{amount}"

    return format_html(
        '<button type="button" class="btn btn-sm {} fw-bold font-monospace clickable-source-btn" '
        'data-ref-type="{}" data-ref-id="{}" title="Click to inspect financial origin & source details">'
        '<i class="bi {} me-1"></i>{}</button>',
        css,
        ref_type,
        ref_id,
        icon,
        text
    )


@register.simple_tag
def clickable_date(date_val, ref_id, ref_type="bank_transaction"):
    """
    Renders clickable date leading directly to transaction details.
    """
    if not date_val:
        return mark_safe('<span class="text-muted">—</span>')
    date_str = date_val.strftime("%d %b %Y") if hasattr(date_val, "strftime") else str(date_val)
    url = f"/transactions/{ref_id}/360/?type={ref_type}"
    return format_html(
        '<a href="{}" class="btn btn-sm btn-link text-decoration-none fw-bold text-dark p-0 clickable-date-cell" '
        'data-ref-type="{}" data-ref-id="{}" title="Click to inspect transaction">'
        '<i class="bi bi-calendar-event me-1 text-primary"></i>{}</a>',
        url,
        ref_type,
        ref_id,
        date_str
    )
