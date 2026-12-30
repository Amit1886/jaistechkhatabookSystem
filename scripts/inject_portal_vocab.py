import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# Comprehensive dictionary of UI phrases discovered across the 15 portals
EXPANDED_PORTAL_TRANSLATIONS = {
    "AI Assistant": {"hi": "एआई सहायक", "mr": "एआय सहाय्यक", "gu": "એઆઈ સહાયક"},
    "API Access": {"hi": "एपीआई पहुंच", "mr": "एपीआय प्रवेश", "gu": "API ઍક્સેસ"},
    "Accepted": {"hi": "स्वीकृत", "mr": "स्वीकारले", "gu": "સ્વીકારાયેલ"},
    "Access Policies": {"hi": "पहुंच नीतियां", "mr": "प्रवेश धोरणे", "gu": "ઍક્સેસ નીતિઓ"},
    "Account": {"hi": "खाता", "mr": "खाते", "gu": "ખાતું"},
    "Add Customer": {"hi": "ग्राहक जोड़ें", "mr": "ग्राहक जोडा", "gu": "ગ્રાહક ઉમેરો"},
    "Add Invoice": {"hi": "बीजक जोड़ें", "mr": "चलन जोडा", "gu": "ઇનવોઇસ ઉમેરો"},
    "Add Product": {"hi": "उत्पाद जोड़ें", "mr": "उत्पादन जोडा", "gu": "પ્રોડક્ટ ઉમેરો"},
    "Add Payment": {"hi": "भुगतान जोड़ें", "mr": "पेमेंट जोडा", "gu": "ચુકવણી ઉમેરો"},
    "All Categories": {"hi": "सभी श्रेणियां", "mr": "सर्व श्रेणी", "gu": "બધી કેટેગરીઓ"},
    "All Invoices": {"hi": "सभी बीजक", "mr": "सर्व चलने", "gu": "બધા ઇનવોઇસ"},
    "All Products": {"hi": "सभी उत्पाद", "mr": "सर्व उत्पादने", "gu": "બધી પ્રોડક્ટ્સ"},
    "Analytics": {"hi": "विश्लेषण", "mr": "विश्लेषण", "gu": "વિશ્લેષણ"},
    "Balance": {"hi": "शेष राशि (बैलेंस)", "mr": "शिल्लक", "gu": "બાકી રકમ (બેલેન્સ)"},
    "Bank Account": {"hi": "बैंक खाता", "mr": "बँक खाते", "gu": "બેંક ખાતું"},
    "Bill To": {"hi": "बिल प्राप्तकर्ता", "mr": "बिल प्राप्तकर्ता", "gu": "બિલ પ્રાપ્તકર્તા"},
    "Billing": {"hi": "बिलिंग", "mr": "बिलिंग", "gu": "બિલિંગ"},
    "Cancel": {"hi": "रद्द करें", "mr": "रद्द करा", "gu": "રદ કરો"},
    "Category": {"hi": "श्रेणी", "mr": "वर्ग / श्रेणी", "gu": "શ્રેણી / કેટેગરી"},
    "Clear Filters": {"hi": "फ़िल्टर साफ़ करें", "mr": "फिल्टर साफ करा", "gu": "ફિલ્ટર્સ સાફ કરો"},
    "Close": {"hi": "बंद करें", "mr": "बंद करा", "gu": "બંધ કરો"},
    "Customer": {"hi": "ग्राहक", "mr": "ग्राहक", "gu": "ગ્રાહક"},
    "Daily Sales": {"hi": "दैनिक बिक्री", "mr": "दैनिक विक्री", "gu": "દૈનિક વેચાણ"},
    "Date Range": {"hi": "दिनांक सीमा", "mr": "दिनांक श्रेणी", "gu": "તારીખ મર્યાદા"},
    "Delete": {"hi": "हटाएं", "mr": "हटवा", "gu": "કાઢી નાખો"},
    "Details": {"hi": "विवरण", "mr": "तपशील", "gu": "વિગતો"},
    "Due Date": {"hi": "नियत तारीख", "mr": "देय तारीख", "gu": "પાકતી તારીખ"},
    "Edit": {"hi": "संपादित करें", "mr": "संपादित करा", "gu": "ફેરફાર કરો"},
    "Email": {"hi": "ईमेल", "mr": "ईमेल", "gu": "ઇમેઇલ"},
    "Filter by Status": {"hi": "स्थिति अनुसार फ़िल्टर करें", "mr": "स्थितीनुसार फिल्टर करा", "gu": "સ્થિતિ પ્રમાણે ફિલ્ટર કરો"},
    "General Settings": {"hi": "सामान्य सेटिंग्स", "mr": "सामान्य सेटिंग्ज", "gu": "સામાન્ય સેટિંગ્સ"},
    "Help": {"hi": "सहायता", "mr": "मदत", "gu": "મદદ"},
    "History": {"hi": "इतिहास", "mr": "इतिहास", "gu": "ઇતિહાસ"},
    "Invoice": {"hi": "बीजक (चालान)", "mr": "चलन", "gu": "ઇનવોઇસ"},
    "Invoices": {"hi": "बीजक (Invoices)", "mr": "चलने (Invoices)", "gu": "ઇનવોઇસિસ"},
    "Item Name": {"hi": "वस्तु का नाम", "mr": "वस्तूचे नाव", "gu": "આઇટમનું નામ"},
    "Last 30 Days": {"hi": "पिछले 30 दिन", "mr": "मागील 30 दिवस", "gu": "છેલ્લા 30 દિવસ"},
    "Monthly Report": {"hi": "मासिक रिपोर्ट", "mr": "मासिक अहवाल", "gu": "માસિક અહેવાલ"},
    "New Order": {"hi": "नया ऑर्डर", "mr": "नवीन ऑर्डर", "gu": "નવો ઓર્ડર"},
    "Order Date": {"hi": "ऑर्डर दिनांक", "mr": "ऑर्डर तारीख", "gu": "ઓર્ડર તારીખ"},
    "Payment Method": {"hi": "भुगतान विधि", "mr": "पेमेंट पद्धत", "gu": "ચુકવણી પદ્ધતિ"},
    "Payment Status": {"hi": "भुगतान स्थिति", "mr": "पेमेंट स्थिती", "gu": "ચુકવણી સ્થિતિ"},
    "Pending": {"hi": "लंबित", "mr": "प्रलंबित", "gu": "બાકી / પેન્ડિંગ"},
    "Phone": {"hi": "फ़ोन", "mr": "फोन", "gu": "ફોન"},
    "Print": {"hi": "प्रिंट करें", "mr": "प्रिंट करा", "gu": "પ્રિન્ટ કરો"},
    "Save Changes": {"hi": "परिवर्तन सहेजें", "mr": "बदल जतन करा", "gu": "ફેરફારો સાચવો"},
    "Total Amount": {"hi": "कुल राशि", "mr": "एकूण रक्कम", "gu": "કુલ રકમ"},
    "Unit Price": {"hi": "इकाई मूल्य", "mr": "युनिट किंमत", "gu": "એકમ દીઠ ભાવ"},
    "Supplier": {"hi": "आपूर्तिकर्ता", "mr": "पुरवठादार", "gu": "સપ્લાયર"},
    "Vendor": {"hi": "विक्रेता", "mr": "विक्रेता", "gu": "વિક્રેતા"},
    "Product": {"hi": "उत्पाद", "mr": "उत्पादन", "gu": "પ્રોડક્ટ"},
    "Stock": {"hi": "स्टॉक (साठा)", "mr": "साठा (स्टॉक)", "gu": "સ્ટોક"},
    "Rate": {"hi": "दर", "mr": "दर", "gu": "દર"},
    "Subtotal": {"hi": "उपयोग (Subtotal)", "mr": "उप-एकूण", "gu": "પેટા સરવાળો"}
}

from scripts.inject_frontend_translations import update_po_file

def inject():
    # Update hi, mr, gu PO catalogs
    from scripts.inject_frontend_translations import FRONTEND_TRANSLATIONS
    FRONTEND_TRANSLATIONS.update(EXPANDED_PORTAL_TRANSLATIONS)
    update_po_file("locale/hi/LC_MESSAGES/django.po", "hi")
    update_po_file("locale/mr/LC_MESSAGES/django.po", "mr")
    update_po_file("locale/gu/LC_MESSAGES/django.po", "gu")

if __name__ == "__main__":
    inject()

