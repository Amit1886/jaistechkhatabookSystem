"""
Standardize Content Studio list templates with ds-* classes and ds-page wrapper.
"""
import pathlib

BASE = pathlib.Path(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")

def standardize_studio(rel_path, replacements):
    p = BASE / rel_path
    if not p.exists():
        print(f"SKIP: {rel_path}")
        return
    src = p.read_text(encoding="utf-8")
    orig = src
    for old, new in replacements:
        src = src.replace(old, new)
    if src != orig:
        p.write_text(src, encoding="utf-8")
        print(f"OK:   {rel_path}")
    else:
        print(f"NCHG: {rel_path}")

# design_list: upgrade btn-primary -> btn-brand, add ds-page wrapper
standardize_studio("content_studio/templates/content_studio/design_list.html", [
    ('class="btn btn-primary"', 'class="btn btn-brand"'),
    ('class="btn btn-outline-primary"', 'class="btn btn-brand-outline"'),
    ('<div class="container-fluid py-4">', '<div class="ds-page container-fluid py-4">'),
])

# brand_list
standardize_studio("content_studio/templates/content_studio/brand_list.html", [
    ('class="btn btn-primary"', 'class="btn btn-brand"'),
    ('class="btn btn-outline-primary"', 'class="btn btn-brand-outline"'),
])

# template_list
standardize_studio("content_studio/templates/content_studio/template_list.html", [
    ('class="btn btn-primary"', 'class="btn btn-brand"'),
    ('class="btn btn-outline-primary"', 'class="btn btn-brand-outline"'),
])

# bulk_factory
standardize_studio("content_studio/templates/content_studio/bulk_factory.html", [
    ('class="btn btn-primary"', 'class="btn btn-brand"'),
    ('class="btn btn-outline-primary"', 'class="btn btn-brand-outline"'),
])

print("Studio templates done.")

