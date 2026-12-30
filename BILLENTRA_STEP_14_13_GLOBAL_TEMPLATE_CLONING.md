# BILLENTRA STEP 14.13 — GLOBAL TEMPLATE CLONING
- `template_designer_view` clones global templates (`created_by_id is None`) into `studio-u{user.id}-{category}-clone-{tpl.id}` and rejects cross-user edits with HTTP 403.
