import os
import sys

# Additional dashboard, POS, accounting and auth phrases
MORE_TRANSLATIONS = {
    "Connect {{ provider }}": {
        "hi": "{{ provider }} कनेक्ट करें",
        "mr": "{{ provider }} कनेक्ट करा",
        "gu": "{{ provider }} કનેક્ટ કરો"
    },
    "Enterprise QA, Font Compatibility, PDF Readiness, and Controlled Language Activation Gate (Phase 13D-6).": {
        "hi": "एंटरप्राइज क्यूए, फ़ॉन्ट अनुकूलता, पीडीएफ तत्परता, और नियंत्रित भाषा सक्रियण गेट (चरण 13D-6)।",
        "mr": "एंटरप्राइझ क्यूए, फॉन्ट सुसंगतता, पीडीएफ सज्जता आणि नियंत्रित भाषा सक्रियकरण गेट (टप्पा 13D-6).",
        "gu": "એન્ટરપ્રાઇઝ QA, ફોન્ટ સુસંગતતા, PDF સજ્જતા અને નિયંત્રિત ભાષા સક્રિયકરણ ગેટ (તબક્કો 13D-6)."
    },
    "Enterprise translation extraction, human review, terminology governance & safe compilation.": {
        "hi": "एंटरप्राइज अनुवाद निष्कर्षण, मानवीय समीक्षा, शब्दावली शासन और सुरक्षित संकलन।",
        "mr": "एंटरप्राइझ भाषांतर निष्कर्षण, मानवी पुनरावलोकन, संज्ञा प्रशासन आणि सुरक्षित संकलन.",
        "gu": "એન્ટરપ્રાઇઝ અનુવાદ નિષ્કર્ષણ, માનવ સમીક્ષા, પરિભાષા શાસન અને સુરક્ષિત સંકલન."
    },
    "Extracted": {"hi": "निष्कर्षित", "mr": "निष्कासित", "gu": "નિષ્કર્ષિત"},
    "Extracted Translation Catalog": {
        "hi": "निष्कर्षित अनुवाद कैटलॉग",
        "mr": "निष्कासित भाषांतर कॅटलॉग",
        "gu": "નિષ્કર્ષિત અનુવાદ કેટલોગ"
    },
    "Financial & Legal Governance Active": {
        "hi": "वित्तीय एवं कानूनी शासन सक्रिय",
        "mr": "वित्तीय आणि कायदेशीर प्रशासन सक्रिय",
        "gu": "નાણાકીય અને કાનૂની શાસન સક્રિય"
    },
    "Font & PDF Engine": {"hi": "फ़ॉन्ट एवं पीडीएफ इंजन", "mr": "फॉन्ट आणि पीडीएफ इंजिन", "gu": "ફોન્ટ અને પીડીએફ એન્જિન"},
    "Font Support": {"hi": "फ़ॉन्ट समर्थन", "mr": "फॉन्ट समर्थन", "gu": "ફોન્ટ સપોર્ટ"},
    "Global Language Readiness & Quality Assurance Dashboard": {
        "hi": "वैश्विक भाषा तत्परता एवं गुणवत्ता आश्वासन डैशबोर्ड",
        "mr": "जागतिक भाषा सज्जता आणि गुणवत्ता आश्वासन डॅशबोर्ड",
        "gu": "ગ્લોબલ ભાષા સજ્જતા અને ગુણવત્તા ખાતરી ડેશબોર્ડ"
    },
    "Grand Total": {"hi": "अंतिम कुल योग", "mr": "एकूण बेरीज", "gu": "કુલ સરવાળો"},
    "Inactive": {"hi": "निष्क्रिय", "mr": "निष्क्रिय", "gu": "નિષ્ક્રિય"},
    "Invoice No": {"hi": "बीजक संख्या", "mr": "चलन क्रमांक", "gu": "ઇનવોઇસ નંબર"},
    "Language Name": {"hi": "भाषा का नाम", "mr": "भाषेचे नाव", "gu": "ભાષાનું નામ"},
    "Language Readiness & Controlled Activation Matrix": {
        "hi": "भाषा तत्परता और नियंत्रित सक्रियण मैट्रिक्स",
        "mr": "भाषा सज्जता आणि नियंत्रित सक्रियकरण मॅट्रिक्स",
        "gu": "ભાષા સજ્જતા અને નિયંત્રિત સક્રિયકરણ મેટ્રિક્સ"
    },
    "Loading translation items...": {
        "hi": "अनुवाद आइटम लोड हो रहे हैं...",
        "mr": "भाषांतर घटक लोड होत आहेत...",
        "gu": "અનુવાદ આઇટમ્સ લોડ થઈ રહી છે..."
    },
    "Login as": {"hi": "के रूप में लॉग इन करें", "mr": "म्हणून लॉग इन करा", "gu": "તરીકે લૉગિન કરો"},
    "Login to Billentra": {"hi": "बिलेंट्रा में लॉग इन करें", "mr": "बिलेंट्रामध्ये लॉग इन करा", "gu": "બિલેન્ટ્રામાં લૉગિન કરો"},
    "Login via OTP instead of password": {
        "hi": "पासवर्ड के बजाय ओटीपी के माध्यम से लॉग इन करें",
        "mr": "पासवर्डऐवजी ओटीपीद्वारे लॉग इन करा",
        "gu": "પાસવર્ડને બદલે OTP દ્વારા લૉગિન કરો"
    },
    "Missing": {"hi": "अनुपलब्ध", "mr": "गहाळ", "gu": "ખૂટે છે"},
    "Narration": {"hi": "विवरण (Narration)", "mr": "तपशील (Narration)", "gu": "વિગત (Narration)"},
    "No lines.": {"hi": "कोई प्रविष्टि नहीं।", "mr": "कोणत्याही ओळी नाहीत.", "gu": "કોઈ લાઇન નથી."},
    "Owners": {"hi": "मालिक", "mr": "मालक", "gu": "માલિકો"},
    "PDF Status": {"hi": "पीडीएफ स्थिति", "mr": "पीडीएफ स्थिती", "gu": "પીડીએફ સ્થિતિ"},
    "Passed": {"hi": "सफल", "mr": "उत्तीर्ण", "gu": "પાસ થયેલ"},
    "Pending Review": {"hi": "समीक्षा लंबित", "mr": "पुनरावलोकन प्रलंबित", "gu": "સમીક્ષા બાકી"},
    "Production Enabled": {"hi": "उत्पादन सक्षम", "mr": "उत्पादनामध्ये सक्षम", "gu": "ઉત્પાદન સક્ષમ"},
    "Production Status": {"hi": "उत्पादन स्थिति", "mr": "उत्पादन स्थिती", "gu": "ઉત્પાદન સ્થિતિ"},
    "QA Audit": {"hi": "क्यूए ऑडिट", "mr": "क्यूए ऑडिट", "gu": "QA ઓડિટ"},
    "RTL Status": {"hi": "आरटीएल स्थिति", "mr": "आरटीएल स्थिती", "gu": "RTL સ્થિતિ"},
    "Ready": {"hi": "तैयार", "mr": "तयार", "gu": "તૈયાર"},
    "Refresh Matrix": {"hi": "मैट्रिक्स रीफ़्रेश करें", "mr": "मॅट्रिक्स रीफ्रेश करा", "gu": "મેટ્રિક્સ રિફ્રેશ કરો"},
    "Review Pending": {"hi": "समीक्षा लंबित", "mr": "पुनरावलोकन प्रलंबित", "gu": "સમીક્ષા બાકી"},
    "Roadmap Candidates": {"hi": "रोडमैप उम्मीदवार", "mr": "रोडमॅप उमेदवार", "gu": "રોડમેપ ઉમેદવારો"},
    "Search strings...": {"hi": "स्ट्रिंग्स खोजें...", "mr": "स्ट्रिंग्स शोधा...", "gu": "સ્ટ્રિંગ્સ શોધો..."},
    "Sign In With Google": {"hi": "गूगल के साथ साइन इन करें", "mr": "गूगलसह साइन इन करा", "gu": "Google સાથે સાઇન ઇન કરો"},
    "Sign In With {{ provider }}": {
        "hi": "{{ provider }} के साथ साइन इन करें",
        "mr": "{{ provider }} सह साइन इन करा",
        "gu": "{{ provider }} સાથે સાઇન ઇન કરો"
    },
    "Sign Up": {"hi": "साइन अप करें", "mr": "साइन अप करा", "gu": "સાઇન અપ કરો"},
    "Signup": {"hi": "साइन अप", "mr": "साइन अप", "gu": "સાઇન અપ"},
    "Source Location": {"hi": "स्रोत स्थान", "mr": "स्रोत स्थान", "gu": "સ્ત્રોત સ્થાન"},
    "Staff": {"hi": "स्टाफ", "mr": "कर्मचारी", "gu": "સ્ટાફ"},
    "Status & Actions": {"hi": "स्थिति और कार्रवाइयां", "mr": "स्थिती आणि कृती", "gu": "સ્થિતિ અને ક્રિયાઓ"},
    "Strict Policy": {"hi": "सख्त नीति", "mr": "कडक धोरण", "gu": "કડક નીતિ"},
    "Sundry": {"hi": "विविध (Sundry)", "mr": "विविध (Sundry)", "gu": "પરચૂરણ (Sundry)"},
    "TAX INVOICE": {"hi": "कर बीजक (TAX INVOICE)", "mr": "कर चलन (TAX INVOICE)", "gu": "ટેક્સ ઇનવોઇસ"},
    "Target Language": {"hi": "लक्षित भाषा", "mr": "लक्ष्य भाषा", "gu": "લક્ષ્ય ભાષા"},
    "Target Languages": {"hi": "लक्षित भाषाएँ", "mr": "लक्ष्य भाषा", "gu": "લક્ષ્ય ભાષાઓ"},
    "This is a computer-generated receipt.": {
        "hi": "यह एक कंप्यूटर जनित रसीद है।",
        "mr": "ही संगणक जनरेट केलेली पावती आहे.",
        "gu": "આ કોમ્પ્યુટર જનરેટેડ રસીદ છે."
    },
    "Total Discovered Strings": {"hi": "कुल खोजी गई स्ट्रिंग्स", "mr": "एकूण शोधलेल्या स्ट्रिंग्स", "gu": "કુલ શોધાયેલ સ્ટ્રિંગ્સ"},
    "Touch Billing Counter": {"hi": "टच बिलिंग काउंटर", "mr": "टच बिलिंग काउंटर", "gu": "ટચ બિલિંગ કાઉન્ટર"},
    "Translation Factory": {"hi": "अनुवाद फैक्ट्री", "mr": "भाषांतर फॅक्टरी", "gu": "અનુવાદ ફેક્ટરી"},
    "Translations containing Debit, Credit, Ledger, Trial Balance, or GST require human review and enforce approved accounting terms.": {
        "hi": "डेबिट, क्रेडिट, लेज़र, ट्रायल बैलेंस या जीएसटी वाले अनुवादों के लिए मानवीय समीक्षा आवश्यक है और अनुमोदित लेखांकन शब्दों को लागू किया जाता है।",
        "mr": "डेबिट, क्रेडिट, लेझर, ट्रायल बॅलन्स किंवा जीएसटी असलेल्या भाषांतरांसाठी मानवी पुनरावलोकन आवश्यक आहे आणि मंजूर लेखा संज्ञा लागू केल्या जातात.",
        "gu": "ઉધાર, જમા, ખાતાવહી, કાચું સરવૈયું અથવા જીએસટી ધરાવતા અનુવાદો માટે માનવ સમીક્ષા જરૂરી છે અને મંજૂર એકાઉન્ટિંગ શરતો લાગુ પડે છે."
    },
    "Type & Governance": {"hi": "प्रकार एवं शासन", "mr": "प्रकार आणि प्रशासन", "gu": "પ્રકાર અને શાસન"},
    "Universal POS": {"hi": "सार्वभौमिक पीओएस", "mr": "युनिव्हर्सल पीओएस", "gu": "સાર્વત્રિક POS"},
    "Untested": {"hi": "अपरिक्षित", "mr": "चाचणी न केलेले", "gu": "બિનપરીક્ષિત"},
    "Untranslated": {"hi": "अनूदित नहीं", "mr": "भाषांतरित नाही", "gu": "અનુવાદ વિનાનું"},
    "You are about to connect a new account from <b>Google</b>.": {
        "hi": "आप <b>Google</b> से एक नया खाता कनेक्ट करने वाले हैं।",
        "mr": "तुम्ही <b>Google</b> वरून नवीन खाते कनेक्ट करणार आहात.",
        "gu": "તમે <b>Google</b> પરથી નવું એકાઉન્ટ કનેક્ટ કરવા જઈ રહ્યા છો."
    },
    "You are about to connect a new account from <b>{{ provider }}</b>.": {
        "hi": "आप <b>{{ provider }}</b> से एक नया खाता कनेक्ट करने वाले हैं।",
        "mr": "तुम्ही <b>{{ provider }}</b> वरून नवीन खाते कनेक्ट करणार आहात.",
        "gu": "તમે <b>{{ provider }}</b> પરથી નવું એકાઉન્ટ કનેક્ટ કરવા જઈ રહ્યા છો."
    },
    "You are about to sign in using your <b>Google</b> account.": {
        "hi": "आप अपने <b>Google</b> खाते का उपयोग करके साइन इन करने वाले हैं।",
        "mr": "तुम्ही तुमच्या <b>Google</b> खात्याचा वापर करून साइन इन करणार आहात.",
        "gu": "તમે તમારા <b>Google</b> એકાઉન્ટનો ઉપયોગ કરીને સાઇન ઇન કરવા જઈ રહ્યા છો."
    },
    "You are about to sign in using your <b>{{ provider }}</b> account.": {
        "hi": "आप अपने <b>{{ provider }}</b> खाते का उपयोग करके साइन इन करने वाले हैं।",
        "mr": "तुम्ही तुमच्या <b>{{ provider }}</b> खात्याचा वापर करून साइन इन करणार आहात.",
        "gu": "તમે તમારા <b>{{ provider }}</b> એકાઉન્ટનો ઉપયોગ કરીને સાઇન ઇન કરવા જઈ રહ્યા છો."
    },
    "You are about to use your {{ provider_name }} account to log in to {{ site_name }}.\n          Please complete the following details.": {
        "hi": "आप {{ site_name }} में लॉग इन करने के लिए अपने {{ provider_name }} खाते का उपयोग करने वाले हैं। कृपया निम्नलिखित विवरण पूर्ण करें।",
        "mr": "{{ site_name }} मध्ये लॉग इन करण्यासाठी तुम्ही तुमचे {{ provider_name }} खाते वापरणार आहात. कृपया खालील तपशील पूर्ण करा.",
        "gu": "{{ site_name }} માં લૉગ ઇન કરવા માટે તમે તમારા {{ provider_name }} એકાઉન્ટનો ઉપયોગ કરવા જઈ રહ્યા છો. કૃપા કરીને નીચેની વિગતો પૂર્ણ કરો."
    }
}

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from scripts.inject_frontend_translations import update_po_file, FRONTEND_TRANSLATIONS

FRONTEND_TRANSLATIONS.update(MORE_TRANSLATIONS)

update_po_file("locale/hi/LC_MESSAGES/django.po", "hi")
update_po_file("locale/mr/LC_MESSAGES/django.po", "mr")
update_po_file("locale/gu/LC_MESSAGES/django.po", "gu")
