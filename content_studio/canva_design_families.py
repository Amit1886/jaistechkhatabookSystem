"""12 original Canva-inspired structural design families for the 86 ERP templates."""

DESIGN_FAMILIES = [
    {"name": "Minimalist", "layout": "left_clean", "accent": "#0f172a", "bg": "#ffffff", "panel": "#f8fafc"},
    {"name": "Modern Corporate", "layout": "top_band", "accent": "#2563eb", "bg": "#ffffff", "panel": "#eff6ff"},
    {"name": "Premium Elegant", "layout": "centered_serif", "accent": "#7c3aed", "bg": "#ffffff", "panel": "#f5f3ff"},
    {"name": "Geometric Creative", "layout": "side_stripe", "accent": "#0d9488", "bg": "#ffffff", "panel": "#f0fdfa"},
    {"name": "Bold Professional", "layout": "dark_header", "accent": "#1e293b", "bg": "#ffffff", "panel": "#e2e8f0"},
    {"name": "Editorial", "layout": "split_header", "accent": "#b45309", "bg": "#ffffff", "panel": "#fffbeb"},
    {"name": "Clean Accounting", "layout": "ruled_ledger", "accent": "#1d4ed8", "bg": "#ffffff", "panel": "#eff6ff"},
    {"name": "Compact Business", "layout": "dense_grid", "accent": "#334155", "bg": "#ffffff", "panel": "#f1f5f9"},
    {"name": "Luxury Dark Accent", "layout": "dark_sidebar", "accent": "#0f172a", "bg": "#ffffff", "panel": "#f8fafc"},
    {"name": "Modern Color Block", "layout": "color_block", "accent": "#0284c7", "bg": "#ffffff", "panel": "#e0f2fe"},
    {"name": "Scandinavian Minimal", "layout": "airy_left", "accent": "#475569", "bg": "#ffffff", "panel": "#f8fafc"},
    {"name": "Contemporary Business", "layout": "card_totals", "accent": "#059669", "bg": "#ffffff", "panel": "#ecfdf5"},
]


def pick_family(template_id: int) -> dict:
    """Return a distinct design family for each template ID (Classic/Compact vs Modern/Detailed)."""
    return DESIGN_FAMILIES[(template_id - 13) % len(DESIGN_FAMILIES)]
