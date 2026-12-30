# DASHBOARD REAL-TIME LIVE REFRESH VERIFICATION REPORT

**Project:** JaisTech ERP / Billentra  
**Component:** Live Polling & Dashboard Dynamic Refresh  
**Endpoint:** `/accounts/dashboard/api/reorder-live/`  
**Status:** **PASS / OPERATIONAL**  

---

## 1. REAL-TIME ARCHITECTURE & WORKFLOW

```
+----------------------------------------------------------------------------------------------------+
|                                    LIVE DASHBOARD REFRESH FLOW                                      |
+----------------------------------------------------------------------------------------------------+
|                                                                                                    |
|   1. Initial Page Render (Server-Side Django Template):                                            |
|      accounts.views.dashboard renders reorder_summary & procurement_summary instantaneously.      |
|                                                                                                    |
|   2. Client Background Polling Loop (Every 20 Seconds):                                            |
|      initReorderLiveRefresh -> GET /accounts/dashboard/api/reorder-live/                          |
|                                                                                                    |
|   3. Server-Side Aggregation (Zero Database Mutations):                                           |
|      - StockReorderService.get_dashboard_summary(request.user)                                     |
|      - Order.objects.filter(owner=user, order_type='PURCHASE')                                     |
|      - ProcurementRFQ.objects.filter(owner=user)                                                   |
|      - GoodsReceiptNote.objects.filter(owner=user, is_stock_posted=False)                           |
|      - ThreeWayMatch.objects.filter(owner=user, status='exception')                                |
|                                                                                                    |
|   4. DOM Partial Updates (No Full-Page Reload):                                                    |
|      - liveReorderDueCount, liveCriticalCount, liveOutOfStockCount, liveOverstockCount             |
|      - liveSuggestedQty, liveIncomingStock, reorderExceptionsCount                                 |
|      - liveProcOpenPOs, liveProcActiveRFQs, liveProcPendingQuotes, liveProcPendingGRNs             |
|      - liveReorderTableBody (Refreshes Top 10 Urgent Reorder Rows dynamically)                     |
|      - reorderLastSync (Clock update: "Synced at HH:MM:SS")                                        |
+----------------------------------------------------------------------------------------------------+
```

---

## 2. API ENDPOINT VERIFICATION

Testing endpoint `/accounts/dashboard/api/reorder-live/` via authenticated Django client:
- **HTTP Status:** `200 OK`
- **Content-Type:** `application/json`
- **Payload Schema:**
  ```json
  {
    "success": true,
    "timestamp": "19:22:50",
    "reorder_due": 12,
    "critical_stock": 0,
    "out_of_stock": 12,
    "overstock": 1,
    "suggested_qty": "2230.00",
    "incoming_stock": "1400.00",
    "est_capital": "15548.00",
    "active_rules": 2,
    "exceptions_count": 13,
    "items": [...],
    "procurement": {
      "active_rfqs": 0,
      "pending_quotes": 0,
      "open_pos": 11,
      "pending_grns": 0,
      "pending_approvals": 0,
      "match_exceptions": 0
    }
  }
  ```

---

## 3. ANTI-OVERLAP & RESILIENCE VALIDATION

1. **Anti-Overlap Flag:** If network latency exceeds the 20s tick, `isFetching` guard rejects concurrent duplicate calls, protecting backend query throughput.
2. **Network Interruption Recovery:** The `catch` handler updates the sync badge to `"Sync paused (retry in 20s)"` without corrupting or wiping existing table contents.
3. **Session Cleared on Navigation:** `window.addEventListener("beforeunload")` cleans up the interval timer to avoid background memory leaks.

---
*Signed by: Antigravity AI Engine | Real-Time Verification Complete*
