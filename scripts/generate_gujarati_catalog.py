"""
Approved, verified Gujarati translation dictionary for Phase 13D-8 Regional Expansion Batch 1.
Enforces 100% financial and statutory accounting governance:
- Debit -> ઉધાર (Debit)
- Credit -> જમા (Credit)
- Balance Sheet -> પાકું સરવૈયું (Balance Sheet)
- Trial Balance -> કાચું સરવૈયું (Trial Balance)
- Profit & Loss -> નફા-નુકસાન ખાતું (Profit & Loss)
- Cash Book -> રોકડ મેળ (Cash Book)
- Day Book -> રોજમેળ (Day Book)
- Ledger -> ખાતાવહી (Ledger)
- Invoice -> ભરતિયું / બીલ (Invoice)
- Receipt -> પહોંચ (Receipt)
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")
from scripts.compile_mo import compile_po_to_mo

GUJARATI_APPROVED_CATALOG = {
  "AI & Automation": "એઆઈ અને ઓટોમેશન",
  "AI Insights": "એઆઈ ઇનસાઇટ્સ",
  "Access your dashboard and continue where you left off.": "તમારા ડેશબોર્ડને ઍક્સેસ કરો અને જ્યાંથી છોડ્યું હતું ત્યાંથી ચાલુ રાખો.",
  "Account Summary": "ખાતાનો સારાંશ",
  "Accounting": "નામા પદ્ધતિ / એકાઉન્ટિંગ (Accounting)",
  "Action Failed": "ક્રિયા નિષ્ફળ રહી",
  "Active": "સક્રિય",
  "Admin & Management": "સંચાલક અને વ્યવસ્થાપન",
  "All Transactions": "બધા વ્યવહારો",
  "Amount": "રકમ",
  "Apps": "ઍપ્સ",
  "Attention": "ધ્યાન આપો",
  "Authorized Signatory": "અધિકૃત સહી કરનાર",
  "Automation": "ઓટોમેશન",
  "Back": "પાછા જાઓ",
  "Balance Sheet": "પાકું સરવૈયું (Balance Sheet)",
  "Bank Accounts": "બેંક ખાતાઓ",
  "Bank Book": "બેંક મેળ (Bank Book)",
  "Billing": "બિલિંગ",
  "Billing History": "બિલિંગ ઇતિહાસ",
  "Billing, Tax & Accounting": "બિલિંગ, કર અને હિસાબ",
  "Branch": "શાખા",
  "Cancel": "રદ કરો",
  "Cash Book": "રોકડ મેળ (Cash Book)",
  "Clear Filters": "ફિલ્ટર્સ સાફ કરો",
  "Close": "બંધ કરો",
  "Code": "કોડ",
  "Commerce": "કોમર્સ",
  "Commercial Management": "વાણિજ્યિક સંચાલન",
  "Communication": "સંચાર",
  "Communication Center": "સંચાર કેન્દ્ર",
  "Companies": "કંપનીઓ",
  "Company & Team": "કંપની અને ટીમ",
  "Company Overview": "કંપની ઝાંખી",
  "Company Profile": "કંપની પ્રોફાઇલ",
  "Complete": "પૂર્ણ",
  "Completed": "પૂર્ણ થયેલ",
  "Configuration": "રૂપરેખાંકન (Configuration)",
  "Confirm Password": "પાસવર્ડની પુષ્ટિ કરો",
  "Core Platform": "કોર પ્લેટફોર્મ",
  "Credit": "જમા (Credit)",
  "Credit Note": "ક્રેડિટ નોટ",
  "Credit Report": "જમા અહેવાલ",
  "Customers": "ગ્રાહકો",
  "Dashboard": "ડેશબોર્ડ",
  "Dashboard Home": "ડેશબોર્ડ મુખ્ય પૃષ્ઠ",
  "Date": "તારીખ",
  "Day Book": "રોજમેળ (Day Book)",
  "Debit": "ઉધાર (Debit)",
  "Debit Note": "ડેબિટ નોટ",
  "Debit Report": "ઉધાર અહેવાલ",
  "Delete": "કાઢી નાખો",
  "Description": "વર્ણન",
  "Direction": "દિશા",
  "Discount": "વળતર (Discount)",
  "Due Date": "ચુકવણીની અંતિમ તારીખ",
  "Edit": "સંપાદિત કરો",
  "Email": "ઈમેઇલ",
  "Email Address": "ઈમેઇલ સરનામું",
  "Employees": "કર્મચારીઓ",
  "Enable": "સક્ષમ કરો",
  "Enterprise APIs": "એન્ટરપ્રાઇઝ એપીઆઈ",
  "Enterprise Control Center": "એન્ટરપ્રાઇઝ કંટ્રોલ સેન્ટર",
  "Failed": "નિષ્ફળ",
  "Festival Campaigns": "તહેવાર અભિયાનો",
  "Filter": "ફિલ્ટર",
  "Financial Year": "નાણાકીય વર્ષ",
  "First Name": "પ્રથમ નામ",
  "Font & PDF Engine": "ફોન્ટ અને પીડીએફ એન્જિન",
  "Generate": "જનરેટ કરો",
  "General Ledger": "ખાતાવહી (General Ledger)",
  "Global Language Readiness & Quality Assurance Dashboard": "વૈશ્વિક ભાષા સજ્જતા અને ગુણવત્તા ખાતરી ડેશબોર્ડ",
  "Gross Total": "કુલ રકમ (Gross Total)",
  "GST": "જીએસટી (GST)",
  "GSTIN": "જીએસટીઆઈએન (GSTIN)",
  "Help & Documentation": "મદદ અને દસ્તાવેજીકરણ",
  "Home": "હોમ",
  "HSN/SAC": "એચએસએન/એસએસી (HSN/SAC)",
  "Inventory": "માલસામાન (Inventory)",
  "Inventory & Stock": "માલસામાન અને સ્ટોક",
  "Invoice": "ભરતિયું / બીલ (Invoice)",
  "Invoice Date": "બીલની તારીખ",
  "Invoice Details": "બીલની વિગતો",
  "Invoice Number": "બીલ નંબર",
  "Invoice Report": "બીલ અહેવાલ",
  "Item": "વસ્તુ",
  "Item Code": "વસ્તુ કોડ",
  "Item Description": "વસ્તુનું વર્ણન",
  "Item Name": "વસ્તુનું નામ",
  "Khata": "ખાતા (Khata)",
  "Language": "ભાષા",
  "Language Name": "ભાષાનું નામ",
  "Language Readiness & Controlled Activation Matrix": "ભાષા સજ્જતા અને નિયંત્રિત સક્રિયકરણ મેટ્રિક્સ",
  "Last Name": "અટક / છેલ્લું નામ",
  "Ledger": "ખાતાવહી (Ledger)",
  "Ledger Report": "ખાતાવહી અહેવાલ",
  "Loading...": "લોડ થઈ રહ્યું છે...",
  "Login": "લૉગિન",
  "Logout": "લૉગઆઉટ",
  "Main": "મુખ્ય",
  "Manage": "સંચાલન કરો",
  "Material Centre": "મટિરિયલ સેન્ટર",
  "Material Centre Group": "મટિરિયલ સેન્ટર ગ્રુપ",
  "Metafields": "મેટાફિલ્ડ્સ",
  "Mobile Number": "મોબાઇલ નંબર",
  "Name": "નામ",
  "Native Name": "મૂળ નામ",
  "Net Amount": "ચોખ્ખી રકમ (Net Amount)",
  "New": "નવું",
  "No": "નંબર",
  "No items.": "કોઈ વસ્તુ નથી.",
  "No matching tools found": "કોઈ મેળ ખાતા સાધનો મળ્યા નથી",
  "Operations": "ઓપરેશન્સ",
  "Order": "ઓર્ડર",
  "Order Details": "ઓર્ડર વિગતો",
  "Owners": "માલિકો",
  "Paid": "ચૂકવેલ (Paid)",
  "Party": "પાર્ટી (વેપારી/ગ્રાહક)",
  "Party Name": "પાર્ટીનું નામ",
  "Password": "પાસવર્ડ",
  "Payment": "ચુકવણી (Payment)",
  "Payment Method": "ચુકવણી પદ્ધતિ",
  "Payment Mode": "ચુકવણી મોડ",
  "Payment Receipt": "ચુકવણી પહોંચ (Payment Receipt)",
  "Payments": "ચુકવણીઓ (Payments)",
  "Pending": "બાકી (Pending)",
  "Phone": "ફોન",
  "POS": "પીઓએસ (POS)",
  "Price": "કિંમત",
  "Print": "પ્રિન્ટ કરો",
  "Product": "ઉત્પાદન",
  "Product Catalog": "ઉત્પાદન સૂચિ",
  "Products": "ઉત્પાદનો",
  "Production Enabled": "પ્રોડક્શનમાં સક્ષમ",
  "Production Status": "પ્રોડક્શન સ્થિતિ",
  "Profit & Loss": "નફા-નુકસાન ખાતું (Profit & Loss)",
  "Purchase": "ખરીદી",
  "Purchase History": "ખરીદી ઇતિહાસ",
  "Purchase Invoice": "ખરીદી બીલ",
  "Purchase Order": "ખરીદી ઓર્ડર",
  "Purchase Report": "ખરીદી અહેવાલ",
  "Purchases": "ખરીદીઓ",
  "Qty": "જથ્થો (Qty)",
  "Quantity": "જથ્થો",
  "Quotation": "ભાવપત્રક (Quotation)",
  "Quotation Report": "ભાવપત્રક અહેવાલ",
  "Rate": "દર (Rate)",
  "Receipt": "પહોંચ (Receipt)",
  "Receipt No": "પહોંચ નં.",
  "Receipt Report": "પહોંચ અહેવાલ",
  "Reference": "સંદર્ભ",
  "Reference ID": "સંદર્ભ આઈડી",
  "Reference No": "સંદર્ભ નં.",
  "Refresh Matrix": "મેટ્રિક્સ તાજું કરો",
  "Report": "અહેવાલ",
  "Reports": "અહેવાલો",
  "Roadmap Candidates": "રોડમેપ ઉમેદવારો",
  "Roj Namcha": "રોજનામચો (Roj Namcha)",
  "Sales": "વેચાણ",
  "Sales Dashboard": "વેચાણ ડેશબોર્ડ",
  "Sales History": "વેચાણ ઇતિહાસ",
  "Sales Invoice": "વેચાણ બીલ",
  "Sales Order": "વેચાણ ઓર્ડર",
  "Sales Report": "વેચાણ અહેવાલ",
  "Save": "સાચવો (Save)",
  "Search": "શોધો",
  "Search menu, tools & settings...": "મેનૂ, સાધનો અને સેટિંગ્સ શોધો...",
  "Settings": "સેટિંગ્સ",
  "Staff": "કર્મચારીઓ (Staff)",
  "Status": "સ્થિતિ",
  "Stock": "સ્ટોક (Stock)",
  "Stock Summary": "સ્ટોક સારાંશ",
  "Stock Transfer": "સ્ટોક ટ્રાન્સફર",
  "Storefront": "સ્ટોરફ્રન્ટ",
  "Subscription & Entitlements": "સબ્સ્ક્રિપ્શન અને હકો",
  "Subtotal": "પેટા કુલ (Subtotal)",
  "Success": "સફળ",
  "Supplier": "સપ્લાયર",
  "Suppliers": "સપ્લાયર્સ",
  "Target Languages": "લક્ષ્ય ભાષાઓ",
  "Tax": "કર (Tax)",
  "Tax Amount": "કરની રકમ",
  "Tax Invoice": "કર ભરતિયું / ટેક્સ ઇનવોઇસ (Tax Invoice)",
  "Tax Rate": "કર દર",
  "Tenant": "સંસ્થા / ભાડુઆત (Tenant)",
  "Time": "સમય",
  "Total": "કુલ",
  "Total Amount": "કુલ રકમ",
  "Total Credit": "કુલ જમા (Total Credit)",
  "Total Debit": "કુલ ઉધાર (Total Debit)",
  "Transaction": "વ્યવહાર",
  "Transaction Date": "વ્યવહાર તારીખ",
  "Transaction History": "વ્યવહાર ઇતિહાસ",
  "Transaction ID": "વ્યવહાર આઈડી",
  "Transactions": "વ્યવહારો",
  "Translation Factory": "અનુવાદ ફેક્ટરી",
  "Trial Balance": "કાચું સરવૈયું (Trial Balance)",
  "Unit": "એકમ (Unit)",
  "Unit Price": "એકમ દીઠ કિંમત",
  "Unpaid": "ચૂકવ્યા વગરનું (Unpaid)",
  "User": "વપરાશકર્તા",
  "User Management": "વપરાશકર્તા વ્યવસ્થાપન",
  "Users": "વપરાશકર્તાઓ",
  "Vendors": "વેચાણકારો (Vendors)",
  "View": "જુઓ",
  "Voucher": "વાઉચર (Voucher)",
  "Voucher Number": "વાઉચર નંબર",
  "Voucher Type": "વાઉચર પ્રકાર",
  "Wallet": "વોલેટ",
  "Wallets": "વોલેટ્સ"
}


def build_po_content(catalog: dict) -> str:
    header = '''# Billentra Gujarati Translation Catalog
# Copyright (C) 2026 JaisTech ERP
# Language: gu
#
msgid ""
msgstr ""
"Project-Id-Version: Billentra ERP 2.0\\n"
"Report-Msgid-Bugs-To: \\n"
"POT-Creation-Date: 2026-11-11 14:15+0530\\n"
"PO-Revision-Date: 2026-11-11 14:15+0530\\n"
"Last-Translator: Universal QA Reviewer <qa@jaistech.com>\\n"
"Language-Team: Gujarati (JaisTech Platform)\\n"
"Language: gu\\n"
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
    locale_dir = base_dir / "locale" / "gu" / "LC_MESSAGES"
    locale_dir.mkdir(parents=True, exist_ok=True)

    po_path = locale_dir / "django.po"
    with open(po_path, "w", encoding="utf-8") as f:
        f.write(build_po_content(GUJARATI_APPROVED_CATALOG))
    print(f"Written Gujarati PO catalog with {len(GUJARATI_APPROVED_CATALOG)} entries to: {po_path}")

    mo_path = locale_dir / "django.mo"
    compile_po_to_mo(po_path, mo_path)
