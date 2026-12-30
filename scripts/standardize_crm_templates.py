"""
Standardize CRM list templates to ds-* design system classes.
Applies class substitutions without altering business logic or JS.
"""
import pathlib, re

BASE = pathlib.Path(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")

def apply_ds(path, replacements, wrap_page=True):
    """Apply a list of (old, new) string replacements to a template file."""
    p = BASE / path
    if not p.exists():
        print(f"SKIP (not found): {path}")
        return
    src = p.read_text(encoding="utf-8")
    original = src

    for old, new in replacements:
        src = src.replace(old, new)

    # Wrap {% block content %} body in ds-page if not already there
    if wrap_page and 'class="ds-page"' not in src:
        # Add ds-page div right after the opening block content tag
        src = src.replace(
            '{% block content %}\n',
            '{% block content %}\n<div class="ds-page">\n',
            1
        )
        # Add closing before endblock
        src = src.replace(
            '\n{% endblock %}',
            '\n</div><!-- .ds-page -->\n{% endblock %}',
            1
        )

    if src != original:
        p.write_text(src, encoding="utf-8")
        print(f"OK: {path}")
    else:
        print(f"NO CHANGE: {path}")


# ===========================================================================
# leads_unified.html
# ===========================================================================
apply_ds("crm/templates/crm/leads_unified.html", [
    # Outer page div
    ('<div class="lead-page py-4">', '<div class="ds-page py-4">'),
    # Hero
    ('<div class="lead-hero">', '<div class="ds-hero">'),
    # Filter card
    ('<div class="filter-card">', '<div class="ds-filter-bar">'),
    # Table wrapper
    ('<div class="lead-table">', '<div class="ds-table-wrap"><div class="ds-table-responsive">'),
    # Table element - add ds-table class
    ('<table class="table table-hover" id="leads-table">', '<table class="table ds-table table-hover" id="leads-table">'),
    # close table wrapper - find </table> followed by paginator
    # Status badges -> ds-badge
    ('<span class="badge-status badge-new">', '<span class="ds-badge ds-badge-info">'),
    ('<span class="badge-status badge-hot">', '<span class="ds-badge ds-badge-danger">'),
    ('<span class="badge-status badge-warm">', '<span class="ds-badge ds-badge-warning">'),
    ('<span class="badge-status badge-qualified">', '<span class="ds-badge ds-badge-purple">'),
    ('<span class="badge-status badge-won">', '<span class="ds-badge ds-badge-success">'),
    ('<span class="badge-status badge-lost">', '<span class="ds-badge ds-badge-muted">'),
    ('<span class="badge-status badge-cold">', '<span class="ds-badge ds-badge-info">'),
    ('<span class="badge-status badge-contacted">', '<span class="ds-badge ds-badge-warning">'),
    ('<span class="badge-status badge-inactive">', '<span class="ds-badge ds-badge-muted">'),
    # Empty state
    ('<div class="empty-state">', '<div class="ds-empty">'),
    ('<div class="empty-icon">', '<div class="ds-empty-icon">'),
    # Pagination
    ('<ul class="pagination lead-pagination">', '<ul class="pagination ds-pagination">'),
    # Export button -> btn-brand-outline  
    ('<a class="btn btn-export"', '<a class="btn btn-brand-outline"'),
], wrap_page=False)  # already has lead-page wrapper which we replaced


# ===========================================================================
# deals_list.html
# ===========================================================================
apply_ds("crm/templates/crm/deals_list.html", [
    # Hero
    ('class="deals-hero"', 'class="ds-hero"'),
    ('class="deal-hero"', 'class="ds-hero"'),
    # Filter
    ('class="filter-card"', 'class="ds-filter-bar"'),
    ('class="deals-filter"', 'class="ds-filter-bar"'),
    # Table
    ('class="deals-table"', 'class="ds-table-wrap"'),
    # Badges
    ('class="badge-deal-', 'class="ds-badge ds-badge-'),
], wrap_page=True)


# ===========================================================================
# followups_list.html
# ===========================================================================
apply_ds("crm/templates/crm/followups_list.html", [
    ('class="followup-hero"', 'class="ds-hero"'),
    ('class="filter-card"', 'class="ds-filter-bar"'),
    ('class="followup-table"', 'class="ds-table-wrap"'),
], wrap_page=True)


# ===========================================================================
# calls_list.html
# ===========================================================================
apply_ds("crm/templates/crm/calls_list.html", [
    ('class="calls-hero"', 'class="ds-hero"'),
    ('class="filter-card"', 'class="ds-filter-bar"'),
    ('class="calls-table"', 'class="ds-table-wrap"'),
], wrap_page=True)


# ===========================================================================
# notes_list.html
# ===========================================================================
apply_ds("crm/templates/crm/notes_list.html", [
    ('class="notes-hero"', 'class="ds-hero"'),
    ('class="filter-card"', 'class="ds-filter-bar"'),
    ('class="notes-table"', 'class="ds-table-wrap"'),
], wrap_page=True)


# ===========================================================================
# pipeline_list.html
# ===========================================================================
apply_ds("crm/templates/crm/pipeline_list.html", [
    ('class="pipeline-hero"', 'class="ds-hero"'),
    ('class="filter-card"', 'class="ds-filter-bar"'),
    ('class="pipeline-table"', 'class="ds-table-wrap"'),
], wrap_page=True)


# ===========================================================================
# customer_detail.html
# ===========================================================================
apply_ds("crm/templates/crm/customer_detail.html", [
    ('class="customer-hero"', 'class="ds-hero"'),
    ('class="detail-section"', 'class="ds-detail-section"'),
    ('class="detail-field"', 'class="ds-detail-field"'),
], wrap_page=True)


# ===========================================================================
# customer_360.html
# ===========================================================================
apply_ds("crm/templates/crm/customer_360.html", [
    ('class="customer-hero"', 'class="ds-hero"'),
    ('class="c360-hero"', 'class="ds-hero"'),
], wrap_page=True)


print("\nAll CRM templates processed.")

