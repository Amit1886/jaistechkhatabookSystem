# STEP 66 — BANK CONNECT PROVIDER CAPABILITY MATRIX

**Project Root:** `C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem`  
**Active Branch:** `phase2-design-production`  
**Execution Timestamp:** 2026-11-15T15:29:30+05:30  

---

## 1. SUPPORTED FINANCIAL INSTITUTIONS REGISTRY

In compliance with Step 66 Section 3, Billentra maintains a capability-based registry for 14 major Indian banks plus manual statement import support:

| # | Bank Name | Bank Code | Primary Connection Mode | Real-time Balance | Statement Sync | Corporate Payouts | Status |
|---|---|---|---|:---:|:---:|:---:|---|
| 1 | HDFC Bank | `HDFC` | Direct Corporate API (Enet/CIB) | **Yes** | **Yes** | **Yes** | **Sandbox / Test Active** |
| 2 | ICICI Bank | `ICICI` | Direct Corporate API (CIB) | **Yes** | **Yes** | **Yes** | **Sandbox / Test Active** |
| 3 | State Bank of India | `SBI` | Account Aggregator (AA) | **Yes** | **Yes** | No | **Sandbox / Test Active** |
| 4 | YES Bank | `YES` | Direct Corporate API | **Yes** | **Yes** | **Yes** | **Sandbox / Test Active** |
| 5 | IDFC FIRST Bank | `IDFC` | Direct Corporate API | **Yes** | **Yes** | **Yes** | **Sandbox / Test Active** |
| 6 | Bank of Baroda | `BOB` | Account Aggregator (AA) | **Yes** | **Yes** | No | **Sandbox / Test Active** |
| 7 | Punjab National Bank | `PNB` | Account Aggregator (AA) | **Yes** | **Yes** | No | **Sandbox / Test Active** |
| 8 | Axis Bank | `AXIS` | Direct Corporate API | **Yes** | **Yes** | **Yes** | **Sandbox / Test Active** |
| 9 | Kotak Mahindra Bank | `KOTAK` | Direct Corporate API | **Yes** | **Yes** | **Yes** | **Sandbox / Test Active** |
| 10 | IndusInd Bank | `INDUS` | Direct Corporate API | **Yes** | **Yes** | **Yes** | **Sandbox / Test Active** |
| 11 | Union Bank of India | `UBI` | Account Aggregator (AA) | **Yes** | **Yes** | No | **Sandbox / Test Active** |
| 12 | Canara Bank | `CANARA` | Account Aggregator (AA) | **Yes** | **Yes** | No | **Sandbox / Test Active** |
| 13 | Bank of India | `BOI` | Account Aggregator (AA) | **Yes** | **Yes** | No | **Sandbox / Test Active** |
| 14 | Other Supported Banks | `OTHER` | Manual Statement File Import | No | **Yes** | No | **Production Active** |

---

## 2. CONNECTION METHODS ARCHITECTURE

1. **Direct Corporate Bank API:**
   - Provider Type: `direct_api`
   - Adapter: `DirectCorporateBankAdapter` (`bank_import/adapters.py`)
   - Suitable for: Enterprises with direct API agreements with HDFC, ICICI, YES, IDFC, AXIS, or KOTAK.
2. **RBI-Regulated Account Aggregator (AA):**
   - Provider Type: `account_aggregator`
   - Adapter: `AccountAggregatorAdapter` (`bank_import/adapters.py`)
   - Suitable for: Financial data sharing under the RBI AA framework (Finvu, Setu, Anumati).
3. **Manual / Scheduled Statement File Parser:**
   - Provider Type: `manual_import`
   - Formats: CSV, XLSX, XLS with column auto-detection and format presets.

