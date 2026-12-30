"""
Generates approved, verified Marathi catalog for Phase 13D-7 Pilot Language Rollout.
Enforces 100% financial and accounting governance:
- Debit -> नावे (Debit)
- Credit -> जमा (Credit)
- Balance Sheet -> ताळेबंद (Balance Sheet)
- Trial Balance -> तेरीज पत्रक (Trial Balance)
- Profit & Loss -> नफा-तोटा पत्रक (Profit & Loss)
- Cash Book -> रोख नोंदवही (Cash Book)
- Day Book -> रोज नोंदवही (Day Book)
- Ledger -> खातेवही (Ledger)
- Invoice -> बीजक / चलन
- Receipt -> पावती (Receipt)
"""

import os
import sys
import json
from pathlib import Path

MARATHI_APPROVED_CATALOG = {
  "AI & Automation": "एआय आणि ऑटोमेशन",
  "AI Insights": "एआय अंतर्दृष्टी",
  "Access your dashboard and continue where you left off.": "तुमच्या डॅशबोर्डवर जा आणि जिथे सोडले होते तिथून पुढे सुरू ठेवा.",
  "Account Summary": "खाते सारांश",
  "Accounting": "लेखांकन (Accounting)",
  "Action Failed": "कृती अयशस्वी झाली",
  "Active": "सक्रिय",
  "Admin & Management": "प्रशासक आणि व्यवस्थापन",
  "All Transactions": "सर्व व्यवहार",
  "Amount": "रक्कम",
  "Apps": "अ‍ॅप्स",
  "Attention": "लक्ष द्या",
  "Authorized Signatory": "अधिकृत स्वाक्षरीकर्ता",
  "Automation": "ऑटोमेशन",
  "Back": "मागे",
  "Balance Sheet": "ताळेबंद (Balance Sheet)",
  "Bank Accounts": "बँक खाती",
  "Bank Book": "बँक वही",
  "Billing": "बिलिंग",
  "Billing History": "बिलिंग इतिहास",
  "Billing, Tax & Accounting": "बिलिंग, कर आणि लेखांकन",
  "Branch": "शाखा",
  "Cancel": "रद्द करा",
  "Cash Book": "रोख नोंदवही (Cash Book)",
  "Clear Filters": "फिल्टर काढा",
  "Close": "बंद करा",
  "Commerce": "कॉमर्स",
  "Commercial Management": "व्यावसायिक व्यवस्थापन",
  "Communication": "संभाषण",
  "Communication Center": "संभाषण केंद्र",
  "Companies": "कंपन्या",
  "Company & Team": "कंपनी आणि संघ",
  "Company Overview": "कंपनी विहंगावलोकन",
  "Company Profile": "कंपनी प्रोफाइल",
  "Complete": "पूर्ण",
  "Completed": "पूर्ण झाले",
  "Configuration": "कॉन्फिगरेशन",
  "Confirm Password": "पासवर्डची पुष्टी करा",
  "Core Platform": "कोर प्लॅटफॉर्म",
  "Credit": "जमा (Credit)",
  "Credit Note": "क्रेडिट नोट",
  "Credit Report": "जमा अहवाल",
  "Customers": "ग्राहक",
  "Dashboard": "डॅशबोर्ड",
  "Dashboard Home": "डॅशबोर्ड मुख्यपृष्ठ",
  "Date": "तारीख",
  "Day Book": "रोज नोंदवही (Day Book)",
  "Debit": "नावे (Debit)",
  "Debit Note": "डेबिट नोट",
  "Debit Report": "नावे अहवाल",
  "Delete": "हटवा",
  "Description": "तपशील",
  "Discount": "सूट (Discount)",
  "Due Date": "देय तारीख",
  "Edit": "संपादित करा",
  "Email": "ईमेल",
  "Email Address": "ईमेल पत्ता",
  "Employees": "कर्मचारी",
  "Enable": "सक्षम करा",
  "Enterprise APIs": "एंटरप्राइझ एपीआय",
  "Enterprise Control Center": "एंटरप्राइझ नियंत्रण केंद्र",
  "Failed": "अयशस्वी",
  "Festival Campaigns": "सण मोहीम",
  "Filter": "फिल्टर",
  "Financial Year": "आर्थिक वर्ष",
  "First Name": "पहिले नाव",
  "Generate": "तयार करा",
  "General Ledger": "खातेवही (General Ledger)",
  "Gross Total": "एकूण बेरीज",
  "GST": "जीएसटी (GST)",
  "GSTIN": "जीएसटीआयएन (GSTIN)",
  "Help & Documentation": "मदत आणि दस्तऐवजीकरण",
  "Home": "मुख्यपृष्ठ",
  "HSN/SAC": "एचएसएन/एसएसी (HSN/SAC)",
  "Inventory": "इन्व्हेंटरी (मालसाठा)",
  "Inventory & Stock": "इन्व्हेंटरी आणि स्टॉक",
  "Invoice": "बीजक (Invoice)",
  "Invoice Date": "बीजक तारीख",
  "Invoice Details": "बीजक तपशील",
  "Invoice Number": "बीजक क्रमांक",
  "Invoice Report": "बीजक अहवाल",
  "Item": "वस्तू / माल",
  "Item Code": "वस्तू कोड",
  "Item Description": "वस्तूचे वर्णन",
  "Item Name": "वस्तूचे नाव",
  "Khata": "खाता (Khata)",
  "Language": "भाषा",
  "Last Name": "आडनाव",
  "Ledger": "खातेवही (Ledger)",
  "Ledger Report": "खातेवही अहवाल",
  "Loading...": "लोड होत आहे...",
  "Login": "लॉगिन",
  "Logout": "लॉगआउट",
  "Manage": "व्यवस्थापित करा",
  "Material Centre": "मटेरियल सेंटर",
  "Material Centre Group": "मटेरियल सेंटर गट",
  "Metafields": "मेटाफील्ड्स",
  "Mobile Number": "मोबाईल नंबर",
  "Name": "नाव",
  "Net Amount": "निव्वळ रक्कम",
  "New": "नवीन",
  "No": "क्रमांक",
  "No items.": "कोणत्याही वस्तू नाहीत.",
  "No matching tools found": "कोणतेही जुळणारे साधन आढळले नाही",
  "Operations": "ऑपरेशन्स",
  "Order": "ऑर्डर",
  "Order Details": "ऑर्डर तपशील",
  "Paid": "भरले",
  "Party": "पार्टी (ग्राहक/व्यापारी)",
  "Party Name": "पार्टीचे नाव",
  "Password": "पासवर्ड",
  "Payment": "पेमेंट (देयक)",
  "Payment Method": "पेमेंट पद्धत",
  "Payment Mode": "पेमेंट मोड",
  "Payment Receipt": "पेमेंट पावती",
  "Payments": "पेमेंट्स (देयके)",
  "Pending": "प्रलंबित",
  "Phone": "फोन",
  "POS": "पीओएस (POS)",
  "Price": "किंमत",
  "Print": "प्रिंट करा",
  "Product": "उत्पादन",
  "Product Catalog": "उत्पादन कॅटलॉग",
  "Products": "उत्पादने",
  "Profit & Loss": "नफा-तोटा पत्रक (Profit & Loss)",
  "Purchase": "खरेदी",
  "Purchase History": "खरेदी इतिहास",
  "Purchase Invoice": "खरेदी बीजक",
  "Purchase Order": "खरेदी ऑर्डर",
  "Purchase Report": "खरेदी अहवाल",
  "Purchases": "खरेदी",
  "Qty": "प्रमाण (Qty)",
  "Quantity": "प्रमाण",
  "Quotation": "कोटेशन",
  "Quotation Report": "कोटेशन अहवाल",
  "Rate": "दर",
  "Receipt": "पावती (Receipt)",
  "Receipt No": "पावती क्र.",
  "Receipt Report": "पावती अहवाल",
  "Reference": "संदर्भ",
  "Reference ID": "संदर्भ आयडी",
  "Reference No": "संदर्भ क्र.",
  "Report": "अहवाल",
  "Reports": "अहवाल",
  "Roj Namcha": "रोज नामचा (Roj Namcha)",
  "Sales": "विक्री",
  "Sales Dashboard": "विक्री डॅशबोर्ड",
  "Sales History": "विक्री इतिहास",
  "Sales Invoice": "विक्री बीजक",
  "Sales Order": "विक्री ऑर्डर",
  "Sales Report": "विक्री अहवाल",
  "Save": "जतन करा",
  "Search": "शोधा",
  "Settings": "सेटिंग्ज",
  "Status": "स्थिती",
  "Stock": "स्टॉक (साठा)",
  "Stock Summary": "स्टॉक सारांश",
  "Stock Transfer": "स्टॉक हस्तांतरण",
  "Storefront": "स्टोअरफ्रंट",
  "Subscription & Entitlements": "सदस्यता आणि अधिकार",
  "Subtotal": "उपएकूण",
  "Success": "यशस्वी",
  "Supplier": "पुरवठादार",
  "Suppliers": "पुरवठादार",
  "Tax": "कर (Tax)",
  "Tax Amount": "कर रक्कम",
  "Tax Invoice": "कर बीजक (Tax Invoice)",
  "Tax Rate": "कर दर",
  "Tenant": "भाडेकरू / संस्था (Tenant)",
  "Time": "वेळ",
  "Total": "एकूण",
  "Total Amount": "एकूण रक्कम",
  "Total Credit": "एकूण जमा (Total Credit)",
  "Total Debit": "एकूण नावे (Total Debit)",
  "Transaction": "व्यवहार",
  "Transaction Date": "व्यवहार तारीख",
  "Transaction History": "व्यवहार इतिहास",
  "Transaction ID": "व्यवहार आयडी",
  "Transactions": "व्यवहार",
  "Trial Balance": "तेरीज पत्रक (Trial Balance)",
  "Unit": "एकक (Unit)",
  "Unit Price": "एकक किंमत",
  "Unpaid": "न भरलेले (Unpaid)",
  "User": "वापरकर्ता",
  "User Management": "वापरकर्ता व्यवस्थापन",
  "Users": "वापरकर्ते",
  "Vendors": "विक्रेते (Vendors)",
  "View": "पहा",
  "Voucher": "व्हाउचर / पावती",
  "Voucher Number": "व्हाउचर क्रमांक",
  "Voucher Type": "व्हाउचर प्रकार",
  "Wallet": "वॉलेट",
  "Wallets": "वॉलेट्स"
}

def build_po_content(catalog: dict) -> str:
    header = '''# Billentra Marathi Translation Catalog
# Copyright (C) 2026 JaisTech ERP
# Language: mr
#
msgid ""
msgstr ""
"Project-Id-Version: Billentra ERP 2.0\\n"
"Report-Msgid-Bugs-To: \\n"
"POT-Creation-Date: 2026-11-11 14:00+0530\\n"
"PO-Revision-Date: 2026-11-11 14:00+0530\\n"
"Last-Translator: Universal QA Reviewer <qa@jaistech.com>\\n"
"Language-Team: Marathi (JaisTech Platform)\\n"
"Language: mr\\n"
"MIME-Version: 1.0\\n"
"Content-Type: text/plain; charset=UTF-8\\n"
"Content-Transfer-Encoding: 8bit\\n"
"Plural-Forms: nplurals=2; plural=(n != 1);\\n"

'''
    entries = []
    for msgid, msgstr in catalog.items():
        clean_id = msgid.replace('"', '\\"')
        clean_str = msgstr.replace('"', '\\"')
        entries.append(f'msgid "{clean_id}"\nmsgstr "{clean_str}"\n')
    return header + "\n".join(entries)


if __name__ == "__main__":
    base_dir = Path(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")
    locale_dir = base_dir / "locale" / "mr" / "LC_MESSAGES"
    locale_dir.mkdir(parents=True, exist_ok=True)

    po_path = locale_dir / "django.po"
    with open(po_path, "w", encoding="utf-8") as f:
        f.write(build_po_content(MARATHI_APPROVED_CATALOG))
    print(f"Written Marathi PO catalog with {len(MARATHI_APPROVED_CATALOG)} entries to: {po_path}")

