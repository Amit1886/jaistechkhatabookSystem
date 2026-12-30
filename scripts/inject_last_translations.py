import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# We need exact matches for all missing
LAST_TRANSLATIONS = {
    "Receipt": {"hi": "रसीद", "mr": "पावती", "gu": "રસીદ"},
    "Reference": {"hi": "संदर्भ", "mr": "संदर्भ", "gu": "સંદર્ભ"},
    "Total Credit": {"hi": "कुल क्रेडिट (जमा)", "mr": "एकूण क्रेडिट (जमा)", "gu": "કુલ જમા"},
    "Total Debit": {"hi": "कुल डेबिट (नामे)", "mr": "एकूण डेबिट (नावे)", "gu": "કુલ ઉધાર"},
    "You are about to use your {{ provider_name }} account to log in to {{ site_name }}.\n          Please complete the following details.": {
        "hi": "आप {{ site_name }} में लॉग इन करने के लिए अपने {{ provider_name }} खाते का उपयोग करने वाले हैं।\n          कृपया निम्नलिखित विवरण पूर्ण करें।",
        "mr": "{{ site_name }} मध्ये लॉग इन करण्यासाठी तुम्ही तुमचे {{ provider_name }} खाते वापरणार आहात.\n          कृपया खालील तपशील पूर्ण करा.",
        "gu": "{{ site_name }} માં લૉગ ઇન કરવા માટે તમે તમારા {{ provider_name }} એકાઉન્ટનો ઉપયોગ કરવા જઈ રહ્યા છો.\n          કૃપા કરીને નીચેની વિગતો પૂર્ણ કરો."
    }
}

from scripts.inject_frontend_translations import update_po_file, FRONTEND_TRANSLATIONS

FRONTEND_TRANSLATIONS.update(LAST_TRANSLATIONS)

update_po_file("locale/hi/LC_MESSAGES/django.po", "hi")
update_po_file("locale/mr/LC_MESSAGES/django.po", "mr")
update_po_file("locale/gu/LC_MESSAGES/django.po", "gu")

