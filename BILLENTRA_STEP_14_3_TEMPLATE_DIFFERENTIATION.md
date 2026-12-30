# BILLENTRA STEP 14.3 — TEMPLATE DIFFERENTIATION
- Each of the 10 designs has a distinct `layout_class`, header structure, table column set (`HSN/SAC`, `CGST/SGST`, `Measurements/Material/Labour` for BOQ, `Hours/Fee Rate` for Service, `Bulk Qty` for Wholesale), `@page { size: A4; margin: 12mm; }`, and `@media print` rules.
- Verified via `EstimateTemplateCollectionTests.test_all_10_estimate_designs_distinct_and_renderable` (**PASS**).
