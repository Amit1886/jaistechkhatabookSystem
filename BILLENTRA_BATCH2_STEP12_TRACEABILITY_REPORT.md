# BILLENTRA BATCH 2 — STEP 12 TRACEABILITY REPORT

- **Service:** `procurement/traceability_service.py` (`get_batch_traceability`)
- **View Integration:** `procurement/views_grn_workflow.py` (`batch_detail`)
- **Chain:** Supplier → Purchase Order → GRN → PurchaseInvoice (via `ThreeWayMatch`) → `StockLedger` → `ProductBatch` → Warehouse → `OrderItem` (Sales)
- **Historical Honesty:** Missing historical supplier/invoice links return `"Historical batch source unavailable"` without fabricating links.
- **Hindi/Hinglish Summary:** Beginner-friendly summary lines generated for shopkeepers.