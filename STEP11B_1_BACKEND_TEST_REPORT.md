# STEP 11B-1 — BACKEND TEST REPORT

**Project:** JaisTech ERP / Billentra  
**Isolated Test Database:** `%TEMP%\billentra-isolated-tests\django-test-phase11b1.sqlite3` (`--settings=khatapro.test_settings`)  

---

## 1. Execution Summary

| Test Command / Suite | Tests Run | Passed | Failures | Errors | Skipped | Duration | Exit Code |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `manage.py test procurement.tests_step11b1_matching --settings=khatapro.test_settings --keepdb -v 2` *(post-final edit)* | 31 | 31 | 0 | 0 | 0 | 49.222s | 0 |
| `manage.py test core.tests_phase11a_inspect_security khataapp.tests.test_p0_security_gap1_gap2 --settings=khatapro.test_settings --keepdb -v 2` | 21 | 21 | 0 | 0 | 0 | 59.237s | 0 |
| `verify_11b1_ui.py` *(Chromium Playwright + StaticLiveServerTestCase)* | 1 | 1 | 0 | 0 | 0 | 48.828s | 0 |

---

## 2. Phase 11B-1 Test Coverage ([procurement/tests_step11b1_matching.py](file:///C:/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/procurement/tests_step11b1_matching.py))

All 31 automated unit/integration tests verify:
1. `test_01_exact_three_way_match`: Clean 3-way match (`MATCHED`), zero variances, zero financial/stock side effects.
2. `test_02_partial_grn_single_bill_clean`: Partial GRN accepted qty matching partial invoice.
3. `test_03_partial_invoicing_disallowed_flags_missing_accepted_line`: Policy `allow_partial_invoicing=False` blocks unbilled accepted PO lines.
4. `test_04_multi_grn_single_invoice`: Consolidated invoice matched across primary + `additional_grn_ids`.
5. `test_05_single_grn_two_partial_invoices_clean`: Two sequential partial invoices within cumulative accepted qty.
6. `test_06_cumulative_overbilling_across_two_invoices`: Second invoice crossing remaining accepted qty flagged `OVER_INVOICED` with positive `net_variance`.
7. `test_07_cancelled_failed_duplicate_prior_invoices_excluded`: Excluded inactive invoices do not exhaust billable balance.
8. `test_08_rejected_damaged_hold_excluded_from_billable`: Rejected, damaged, and quality-hold quantities excluded cleanly.
9. `test_09_unit_conversion_bag_to_kg_match`: `ProductUnit` conversion (`2 bag = 100 kg`) normalizes quantity and unit rate cleanly.
10. `test_10_unit_synonym_conversion_and_missing_unit_error`: Synonym resolution (`"bori"` → `"bag"`) and missing conversion error (`"mystery_crate"`).
11. `test_11_line_identity_grn_item_id_same_product_multiple_lines`: Explicit `grn_item_id` mapping on duplicate-product lines.
12. `test_12_ambiguous_same_product_without_line_mapping_flagged`: Ambiguous multi-line product rejected instead of `.first()`.
13. `test_13_null_product_extra_invoice_line_no_crash`: `product=None` handled cleanly without crashing.
14. `test_14_missing_grn_line_and_duplicate_grn_ref_flagged`: Missing GRN receipt and duplicate GRN line refs detected.
15. `test_15_rate_tolerance_and_absolute_cap`: Configured `2.00%` percentage tolerance and `rate_variance_max_abs` enforcement.
16. `test_16_zero_rate_and_gst_slab_mismatch_flagged`: Zero-price manipulation (`PRICE_MISMATCH`) and `12% vs 18%` GST slab mismatch (`TAX_MISMATCH`).
17. `test_17_gst_amount_rounding_tolerance`: Tax rounding within `₹0.50` accepted vs `₹0.80` flagged `TAX_MISMATCH`.
18. `test_18_gst_inclusive_invoice_extraction`: Inclusive tax rate & taxable base extraction matches PO exclusive base rate.
19. `test_19_item_and_header_discount_reconciliation`: Header discount mirrored on bill matches cleanly; omitted PO discount flagged.
20. `test_20_freight_and_round_off_checks`: PO sundry freight + `<= ₹1.00` round-off match vs excess freight/round-off flagged.
21. `test_21_duplicate_normalized_invoice_number_detection`: Punctuation/whitespace-normalized duplicate bill flagged `DUPLICATE_INVOICE`.
22. `test_22_posted_debit_note_deduction_and_draft_ignored`: `POSTED` purchase `ReturnNote` reduces billable qty; `DRAFT` ignored.
23. `test_23_regression_grn42_and_tax_err_never_false_matched`: Replicates `INV-SUPP-MATCH-01`, `INV-SUPP-QTY-ERR`, `INV-SUPP-PRICE-ERR`, and `INV-SUPP-TAX-ERR` (`0% vs 18%` → `TAX_MISMATCH`).
24. `test_24_validation_guards_and_cross_tenant_rejection`: Unposted GRN, cross-tenant owner, and non-itemized invoice safeguards.
25. `test_25_tolerance_policy_tenant_isolated`: Tenant-scoped `SettingValue` policies never bleed across tenants.
26. `test_26_matching_views_hinglish_ui_and_tenant_isolation`: Dashboard POST -> Detail Hinglish banners, Advanced Details, Exception Queue, and Tenant B `404`.
27. `test_27_invalid_post_params_safe_user_error`: Invalid POST IDs display clean flash alert with zero traceback disclosure.
28. `test_28_price_drop_within_and_beyond_tolerance`: Negative price drop within `-2%` vs `-20%` (`PRICE_MISMATCH`).
29. `test_29_item_level_discount_calculation`: Per-line `discount_amount` metadata reduces taxable base & tax cleanly.
30. `test_30_po_item_id_hierarchy_lookup`: `po_item_id` explicit identity lookup verification.
31. `test_31_multi_grn_http_post_view`: Multi-GRN HTTP form `additional_grn_ids` POST -> `"2 GRNs Merged"`.
