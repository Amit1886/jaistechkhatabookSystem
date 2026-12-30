# PHASE 13D-4: DATE, TIME & TIMEZONE ARCHITECTURE REPORT

## Overview
JaisTech ERP / Billentra operates globally across multiple timezones, notably India (`Asia/Kolkata`), Gulf/Middle East (`Asia/Riyadh`, `Asia/Dubai`), and Western corporate offices (`America/New_York`, `Europe/London`). The date and timezone formatting engine provides centralized, lossless timezone transformations for all client touchpoints.

---

## 1. Storage & Processing Rule
- **Database Storage:** All model timestamps are stored strictly in UTC with timezone awareness enabled (`USE_TZ = True`).
- **Presentation Layer:** All user-facing screens, PDFs, email alerts, and scheduled report summaries pass through `format_datetime_regional()` with company-specific or user-selected timezone profiles.

---

## 2. Regional Date Patterns Supported
| Regional Profile | Locale Code | Date Format | Time Standard | Primary Timezone | Example Output |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **English (India)** | `en_IN` | DD/MM/YYYY | 12-Hour AM/PM | `Asia/Kolkata` | `11/11/2026 02:00 PM` |
| **Hindi (India)** | `hi_IN` | DD/MM/YYYY | 12-Hour AM/PM | `Asia/Kolkata` | `11/11/2026 02:00 PM` |
| **English (US)** | `en_US` | MM/DD/YYYY | 12-Hour AM/PM | `America/New_York` | `11/11/2026 03:30 AM` |
| **English (UK)** | `en_GB` | DD/MM/YYYY | 24-Hour | `Europe/London` | `11/11/2026 08:30` |
| **German (Germany)** | `de_DE` | DD.MM.YYYY | 24-Hour | `Europe/Berlin` | `11.11.2026 09:30` |
| **Arabic (Saudi Arabia)** | `ar_SA` | YYYY/MM/DD | 12-Hour AM/PM | `Asia/Riyadh` | `2026/11/11 11:30 AM` |

---

## 3. Style Variations
- `short`: Terse date only (`11/11/2026` or `11.11.2026`).
- `medium`: Standard day, month abbrev, year, and time (`11-Nov-2026 02:00 PM`).
- `long`: Full verbose representation (`11 November 2026, 02:00 PM`).
- `iso`: Machine-parseable ISO-8601 with timezone offset (`2026-11-11T14:00:00+05:30`).

---

## 4. Verification & Test Evidence
- UTC timestamp `2026-11-11T08:30:00Z` converted to `Asia/Kolkata` verified at `02:00 PM` (14:00 IST).
- Zero ambiguity in fiscal year boundaries and scheduled report delivery windows.

