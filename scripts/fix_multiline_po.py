import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# Read the exact string from missing_mr.txt
with open("scripts/missing_mr.txt", "r", encoding="utf-8") as f:
    raw_str = f.read().strip()

print(f"Raw string repr: {repr(raw_str)}")

def update_po_exact(po_path, lang_code, text, translation):
    with open(po_path, "r", encoding="utf-8") as f:
        content = f.read()

    # Escape newlines for PO file
    escaped_msgid = text.replace('"', '\\"').replace('\n', '\\n"\n"')
    escaped_msgstr = translation.replace('"', '\\"').replace('\n', '\\n"\n"')

    entry = f'\nmsgid "{escaped_msgid}"\nmsgstr "{escaped_msgstr}"\n'
    with open(po_path, "a", encoding="utf-8") as f:
        f.write(entry)

translations = {
    "hi": "आप {{ site_name }} में लॉग इन करने के लिए अपने {{ provider_name }} खाते का उपयोग करने वाले हैं।\n          कृपया निम्नलिखित विवरण पूर्ण करें।",
    "mr": "{{ site_name }} मध्ये लॉग इन करण्यासाठी तुम्ही तुमचे {{ provider_name }} खाते वापरणार आहात.\n          कृपया खालील तपशील पूर्ण करा.",
    "gu": "{{ site_name }} માં લૉગ ઇન કરવા માટે તમે તમારા {{ provider_name }} એકાઉન્ટનો ઉપયોગ કરવા જઈ રહ્યા છો.\n          કૃપા કરીને નીચેની વિગતો પૂર્ણ કરો."
}

for lang in ["hi", "mr", "gu"]:
    update_po_exact(f"locale/{lang}/LC_MESSAGES/django.po", lang, raw_str, translations[lang])

