# BILLENTRA BATCH 5 — BARCODE, QR & LABEL REPORT

- **Offline QR:** `render_offline_qr_data_uri` generates `data:image/png;base64,...` locally using `qrcode` (no external `api.qrserver.com` call).
- **Barcode/SKU:** `generate_unique_product_sku` preserves existing valid SKUs and generates `BLT-...` only when missing; `lookup_product_by_code` enforces `owner=owner`.
- **Hardware Note:** Direct USB/ESC-POS printing is not claimed; existing PDF/print renderer (`printer_config/services/template_renderer.py`) is preserved.