# PHASE 13D-3 — GLOSSARY GOVERNANCE REPORT
## MANDATORY ACCOUNTING, TAX & LEGAL TERMINOLOGY GOVERNANCE

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** Phase 13D-3  
**Scope:** Terminology Governance Dictionary, Prohibited Translation Prevention, and Financial Guardrails

---

## 1. GOVERNANCE MANDATE

In enterprise financial and accounting software, inaccurate translations can cause serious operational misinterpretations, statutory non-compliance, or ledger confusion (e.g., translating "Debit" as "Deduction/Loss" or "Credit" as "Loan/Trust").

Phase 13D-3 embeds an authoritative, enforceable terminology governance dictionary (`MANDATORY_GOVERNANCE_GLOSSARY`) directly into the translation workflow engine.

---

## 2. MANDATORY TERMINOLOGY DICTIONARY

| English Term | Approved Hindi Term | Prohibited / Misleading Translations | Classification | Operational Meaning |
| :--- | :--- | :--- | :---: | :--- |
| **Debit** | **नामे (Debit)** | कटौती, नुकसान, डेबिट | Accounting | Standard double-entry ledger debit |
| **Credit** | **जमा (Credit)** | उधार, विश्वास, क्रेडिट | Accounting | Standard double-entry ledger credit |
| **Ledger** | **खाता बही (Ledger)** | रजिस्टर, किताब | Accounting | General ledger master record |
| **Trial Balance** | **तलपट (Trial Balance)** | परीक्षण संतुलन | Accounting | Double-entry equality audit sheet |
| **GST** | **जीएसटी (GST)** | सामान और सेवा कर | Tax / Statutory | Goods and Services Tax standard |
| **Invoice** | **चालान / बिल (Invoice)** | रसीद, पत्र | Commerce | Official commercial invoice |
| **Purchase** | **खरीद (Purchase)** | क्रय | Commerce | Supplier procurement voucher |
| **Sales** | **बिक्री (Sales)** | विक्रय | Commerce | Revenue generation transaction |
| **Inventory** | **स्टॉक / वस्तु सूची (Inventory)** | गोदाम | Inventory | Merchandise stock on hand |
| **Outstanding** | **बकाया (Outstanding)** | उत्कृष्ट, अद्भुत | Accounting | Unpaid balance or pending dues |
| **Receivable** | **प्राप्य (Receivable)** | लेने योग्य | Accounting | Accounts receivable dues |
| **Payable** | **देय (Payable)** | देने योग्य | Accounting | Accounts payable liabilities |

---

## 3. AUTOMATED ENFORCEMENT & VIOLATION INTERCEPTION

When a reviewer attempts to approve a translation for any string tagged as `is_financial_or_legal`:
1. The candidate translation is parsed against the prohibited list.
2. If any prohibited term is detected (e.g., attempting to translate "Trial Balance" as "परीक्षण संतुलन"), the engine **aborts approval immediately** with HTTP 400 and an explicit governance violation error.

**Verification Result:** Tested in `test_phase13d3_translation_factory.py` — approval intercepted cleanly with:
`"Governance violation: Translation contains prohibited financial term 'परीक्षण संतुलन' for 'Trial Balance'."`

**Status:** **ENFORCED & COMPLIANT**

