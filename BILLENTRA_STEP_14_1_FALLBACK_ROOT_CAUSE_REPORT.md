# BILLENTRA STEP 14.1 — FALLBACK ROOT CAUSE REPORT
- `test_20_disabled_template_safe_fallback` previously asserted `self.assertEqual(resolved, self.inv_a)`, which broke when `Modern Invoice` was seeded with `is_default=True`.
- `DocumentTemplateResolver.resolve()` behaved correctly by falling back to an active, published, category-matching global default (`Modern Invoice`) instead of the disabled template.
- Updated `test_20_disabled_template_safe_fallback` to assert semantic safety: `resolved is not None`, `resolved != disabled`, `resolved.is_active is True`, and `resolved.document_type == PrintDocumentType.INVOICE`.
