# BILLENTRA — OCR REAL DOCUMENT TEST REPORT

**Branch:** `phase2-design-production` | **HEAD:** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`

## Root Causes Diagnosed & Fixed
1. `ai_ocr/forms.py`: `InvoiceImageUploadForm` used `forms.ImageField(accept="image/*")`, rejecting `.pdf` uploads. Fixed to `forms.FileField(accept="image/*,.pdf")` with extension & 15 MB size validation.
2. `ai_ocr/ocr_engine.py`: Added `_windows_media_ocr` fallback when `OPENAI_API_KEY` fails offline (`APIConnectionError`) and `pytesseract` is not installed.

## Test Results
- **Text-based PDF (`fitz` / PyMuPDF):** `PDF: True pymupdf INV-2026-009` — Extracted supplier, invoice number, date, and total.
- **Invalid file (`.exe`):** Rejected by `InvoiceImageUploadForm.clean_image()`.
- **Corrupted PDF:** Handled gracefully (`ok=False`) without crashing or creating records.
- **Offline Image OCR:** `_windows_media_ocr` fallback implemented; WinRT `GetFileFromPathAsync` requires interactive user session on Windows.
- **Accounting Safety:** OCR output remains draft-only until explicit user confirmation.
