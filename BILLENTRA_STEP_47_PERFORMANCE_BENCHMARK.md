# BILLENTRA STEP 47 — PERFORMANCE BENCHMARK

**Date:** 2026-12-02  
**Branch:** `phase2-design-production`  
**Status:** PASS

Measured `/commerce/invoices/1/print/` (1 cold + 10 warm requests):
- **Cold request:** `3990.3 ms` (first-request template compilation & session/middleware warm-up)
- **Warm median:** `23.6 ms`
- **Warm P95:** `25.2 ms`
- **Warm min / max:** `22.4 ms` / `27.1 ms`
