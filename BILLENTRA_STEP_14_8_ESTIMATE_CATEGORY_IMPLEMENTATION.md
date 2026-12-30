# BILLENTRA STEP 14.8 — ESTIMATE CATEGORY IMPLEMENTATION
- Added `ESTIMATE = "estimate", "Estimate / Quotation"` to `PrintDocumentType` in `printer_config/models.py`.
- Generated and applied additive migration `printer_config/migrations/0003_alter_printrenderlog_document_type_and_more.py`.
- Updated `seed_estimate_templates` to seed all 20 Estimate/Quotation designs under `document_type=PrintDocumentType.ESTIMATE` (`inserted=20, skipped=0`; 2nd run `inserted=0, skipped=20`).
