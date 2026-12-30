"""
GST & Accounting Translation Glossary for JaisTech ERP / Billentra.

Provides authoritative, standardized terminology across Indian languages
for GST, Invoicing, Ledgers, Balances, Vouchers, Payments, and Tax Compliance.
Enforces human-approval validation before production deployment.
"""

from typing import Dict, List, Optional, Any

ACCOUNTING_GLOSSARY: Dict[str, Dict[str, Any]] = {
    "TAX INVOICE": {
        "domain": "GST & Invoicing",
        "requires_human_approval": True,
        "definition": "Official legal tax invoice under Section 31 of CGST Act, 2017.",
        "translations": {
            "hi": {"text": "कर बीजक (TAX INVOICE)", "status": "approved", "approved_by": "Tax Legal Panel"},
            "bn": {"text": "কর চালান (Tax Invoice)", "status": "review", "approved_by": None},
            "gu": {"text": "ટેક્સ ઇનવોઇસ (Tax Invoice)", "status": "review", "approved_by": None},
            "mr": {"text": "कर बीजक (Tax Invoice)", "status": "review", "approved_by": None},
            "ta": {"text": "வரி விலைப்பட்டியல் (Tax Invoice)", "status": "review", "approved_by": None},
            "te": {"text": "పన్ను ఇన్‌వాయిస్ (Tax Invoice)", "status": "review", "approved_by": None},
            "ur": {"text": "ٹیکس رسید (Tax Invoice)", "status": "review", "approved_by": None},
        }
    },
    "GSTIN": {
        "domain": "GST Compliance",
        "requires_human_approval": True,
        "definition": "Goods and Services Tax Identification Number (15-character alphanumeric).",
        "translations": {
            "hi": {"text": "जीएसटीआईएन (GSTIN)", "status": "approved", "approved_by": "System Admin"},
            "bn": {"text": "জিএসটিআইএন (GSTIN)", "status": "review", "approved_by": None},
            "gu": {"text": "જીએસટીઆઇએન (GSTIN)", "status": "review", "approved_by": None},
            "mr": {"text": "जीएसटीआयएन (GSTIN)", "status": "review", "approved_by": None},
            "ta": {"text": "ஜிஎஸ்டிஐஎன் (GSTIN)", "status": "review", "approved_by": None},
            "te": {"text": "జిఎస్‌టిఐఎన్ (GSTIN)", "status": "review", "approved_by": None},
            "ur": {"text": "جی ایس ٹی نمبر (GSTIN)", "status": "review", "approved_by": None},
        }
    },
    "Credit Note": {
        "domain": "Accounts & GST",
        "requires_human_approval": True,
        "definition": "Document issued by seller to reduce taxable value or invoice liability.",
        "translations": {
            "hi": {"text": "क्रेडिट नोट (Credit Note)", "status": "approved", "approved_by": "Chartered Accountant Panel"},
            "bn": {"text": "ক্রেডিট নোট (Credit Note)", "status": "review", "approved_by": None},
            "gu": {"text": "ક્રેડિટ નોટ (Credit Note)", "status": "review", "approved_by": None},
            "mr": {"text": "क्रेडिट नोट (Credit Note)", "status": "review", "approved_by": None},
            "ta": {"text": "வரவுக் குறிப்பு (Credit Note)", "status": "review", "approved_by": None},
            "te": {"text": "క్రెడిట్ నోట్ (Credit Note)", "status": "review", "approved_by": None},
            "ur": {"text": "کریڈٹ نوٹ (Credit Note)", "status": "review", "approved_by": None},
        }
    },
    "Debit Note": {
        "domain": "Accounts & GST",
        "requires_human_approval": True,
        "definition": "Document issued by buyer or seller indicating debit made to the account.",
        "translations": {
            "hi": {"text": "डेबिट नोट (Debit Note)", "status": "approved", "approved_by": "Chartered Accountant Panel"},
            "bn": {"text": "ডেবিট নোট (Debit Note)", "status": "review", "approved_by": None},
            "gu": {"text": "ડેબિટ નોટ (Debit Note)", "status": "review", "approved_by": None},
            "mr": {"text": "डेबिट नोट (Debit Note)", "status": "review", "approved_by": None},
            "ta": {"text": "பற்றுக் குறிப்பு (Debit Note)", "status": "review", "approved_by": None},
            "te": {"text": "డెబిట్ నోట్ (Debit Note)", "status": "review", "approved_by": None},
            "ur": {"text": "ڈیبٹ نوٹ (Debit Note)", "status": "review", "approved_by": None},
        }
    },
    "Outstanding Balance": {
        "domain": "Ledger & Balances",
        "requires_human_approval": True,
        "definition": "Unpaid balance remaining on party ledger or invoice account.",
        "translations": {
            "hi": {"text": "बकाया राशि (Outstanding Balance)", "status": "approved", "approved_by": "Accounting Lead"},
            "bn": {"text": "বকেয়া ব্যালেন্স (Outstanding Balance)", "status": "review", "approved_by": None},
            "gu": {"text": "બાકી રકમ (Outstanding Balance)", "status": "review", "approved_by": None},
            "mr": {"text": "बाकी रक्कम (Outstanding Balance)", "status": "review", "approved_by": None},
            "ta": {"text": "நிலுவைத் தொகை (Outstanding Balance)", "status": "review", "approved_by": None},
            "te": {"text": "బకాయి మొత్తం (Outstanding Balance)", "status": "review", "approved_by": None},
            "ur": {"text": "بقایا رقم (Outstanding Balance)", "status": "review", "approved_by": None},
        }
    },
    "Party Ledger": {
        "domain": "Ledger Accounting",
        "requires_human_approval": True,
        "definition": "Double-entry book of accounts representing debits and credits of a specific party.",
        "translations": {
            "hi": {"text": "खाता बही (Party Ledger)", "status": "approved", "approved_by": "Khata Lead"},
            "bn": {"text": "পার্টির খতিয়ান (Party Ledger)", "status": "review", "approved_by": None},
            "gu": {"text": "ખાતાવહી (Party Ledger)", "status": "review", "approved_by": None},
            "mr": {"text": "खातावही (Party Ledger)", "status": "review", "approved_by": None},
            "ta": {"text": "பேரேடு (Party Ledger)", "status": "review", "approved_by": None},
            "te": {"text": "ఖాతా వివరాలు (Party Ledger)", "status": "review", "approved_by": None},
            "ur": {"text": "کھاتہ بہی (Party Ledger)", "status": "review", "approved_by": None},
        }
    },
    "Payment Voucher": {
        "domain": "Cash & Bank Vouchers",
        "requires_human_approval": True,
        "definition": "Accounting voucher acknowledging disbursement of funds.",
        "translations": {
            "hi": {"text": "भुगतान वाउचर (Payment Voucher)", "status": "approved", "approved_by": "Finance Controller"},
            "bn": {"text": "পেমেন্ট ভাউচার (Payment Voucher)", "status": "review", "approved_by": None},
            "gu": {"text": "ચુકવણી વાઉચર (Payment Voucher)", "status": "review", "approved_by": None},
            "mr": {"text": "पेमेंट व्हाउचर (Payment Voucher)", "status": "review", "approved_by": None},
            "ta": {"text": "பணம் செலுத்தும் வவுச்சர் (Payment Voucher)", "status": "review", "approved_by": None},
            "te": {"text": "చెల్లింపు వోచర్ (Payment Voucher)", "status": "review", "approved_by": None},
            "ur": {"text": "ادائیگی واؤچر (Payment Voucher)", "status": "review", "approved_by": None},
        }
    },
}


def get_glossary_term(term: str) -> Optional[Dict[str, Any]]:
    return ACCOUNTING_GLOSSARY.get(term)


def get_term_translation(term: str, lang_code: str) -> Optional[str]:
    entry = ACCOUNTING_GLOSSARY.get(term)
    if not entry:
        return None
    trans_map = entry.get("translations", {})
    trans = trans_map.get(lang_code)
    if trans and (trans.get("status") == "approved" or not entry.get("requires_human_approval")):
        return trans.get("text")
    return None


def list_glossary_terms() -> List[Dict[str, Any]]:
    results = []
    for term, data in ACCOUNTING_GLOSSARY.items():
        results.append({
            "term": term,
            "domain": data["domain"],
            "requires_human_approval": data["requires_human_approval"],
            "definition": data["definition"],
            "translations_count": len(data["translations"]),
            "approved_count": sum(1 for t in data["translations"].values() if t.get("status") == "approved"),
        })
    return results

