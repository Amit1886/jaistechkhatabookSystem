# PHASE 13D-4: CLIENT & FLUTTER REST API SPECIFICATION

## Overview
To ensure complete consistency across Web, Flutter Mobile, Android POS, and third-party integrations, the regional formatting engine provides standardized REST endpoints.

---

## 1. Endpoints
### A. GET `/settings/api/locale/regional-profile/`
Returns the regional formatting profile for a requested locale (or defaults to `en_IN`).

**Query Parameters:**
- `locale`: Optional (e.g. `hi_IN`, `en_US`, `de_DE`, `ar_SA`).

**Response (HTTP 200):**
```json
{
  "status": "success",
  "locale": "en_IN",
  "profile": {
    "name": "English (India)",
    "number_system": "lakh_crore",
    "decimal_separator": ".",
    "thousand_separator": ",",
    "currency_code": "INR",
    "currency_symbol": "₹",
    "currency_symbol_position": "before",
    "currency_precision": 2,
    "date_format": "DD/MM/YYYY",
    "time_format": "12_hour",
    "timezone": "Asia/Kolkata",
    "phone_format": "+91 XXXXX XXXXX"
  },
  "available_locales": ["en_IN", "hi_IN", "en_US", "en_GB", "de_DE", "ar_SA"]
}
```

---

### B. POST `/settings/api/locale/format/`
Allows clients to request authoritative backend formatting for numerical figures, currencies, dates, measurement units, and phone numbers.

**Payload Actions:**
1. **Number Formatting:**
   ```json
   {
     "action": "number",
     "value": 1234567.89,
     "locale": "hi_IN",
     "decimal_places": 2
   }
   ```
   *Response:* `{"status": "success", "formatted": "12,34,567.89"}`

2. **Currency Formatting:**
   ```json
   {
     "action": "currency",
     "amount": 89130.36,
     "currency_code": "INR",
     "locale": "en_IN"
   }
   ```
   *Response:* `{"status": "success", "formatted": "₹89,130.36", "currency": "INR"}`

3. **Datetime Formatting:**
   ```json
   {
     "action": "datetime",
     "datetime": "2026-11-11T08:30:00Z",
     "timezone": "Asia/Kolkata",
     "style": "medium"
   }
   ```
   *Response:* `{"status": "success", "formatted": "11-Nov-2026 02:00 PM", "timezone": "Asia/Kolkata"}`

4. **Unit Formatting:**
   ```json
   {
     "action": "unit",
     "quantity": 50,
     "unit": "kg"
   }
   ```
   *Response:* `{"status": "success", "formatted": "50 Kg"}`

5. **Phone Formatting:**
   ```json
   {
     "action": "phone",
     "phone": "9876543210",
     "country": "IN"
   }
   ```
   *Response:* `{"status": "success", "formatted": "+91 98765 43210"}`

