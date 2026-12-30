# BILLENTRA STEP 14.7 — ARCHITECTURE DECISION
- **Decision:** Add a dedicated `ESTIMATE = "estimate", "Estimate / Quotation"` member to `PrintDocumentType` in a future additive migration (`makemigrations printer_config`), keeping `ORDER_SLIP` intact for Order Slips.
- **Safe Implementation Plan:**
  1. Add `ESTIMATE = "estimate", "Estimate / Quotation"` to `PrintDocumentType` + additive `AlterField` migration.
  2. Update `seed_estimate_templates` to target `PrintDocumentType.ESTIMATE` (and optionally migrate `billentra-est-*` records with a reversible data migration).
  3. `UserPrintTemplate`, `DocumentTemplateResolver`, `DocumentContextBuilder`, and `document_templates_settings` automatically isolate `estimate` from `order_slip` with zero duplicate engines.
