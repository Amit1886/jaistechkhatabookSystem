import os

new_entries = """
# ==============================================================================
# VENDOR ADMIN & PORTAL NAVIGATION
# ==============================================================================
msgid "Portal"
msgstr "पोर्टल"

msgid "E-commerce"
msgstr "ई-कॉमर्स"

msgid "Catalog"
msgstr "कैटलॉग"

msgid "Cart"
msgstr "कार्ट"

msgid "Orders"
msgstr "ऑर्डर"

msgid "Support Chat"
msgstr "सहायता चैट"

msgid "Purchases"
msgstr "खरीद"

msgid "Purchase History"
msgstr "खरीद इतिहास"

msgid "Overview"
msgstr "सिंहावलोकन"

msgid "Catalogs"
msgstr "कैटलॉग"

msgid "Rollouts"
msgstr "रोलआउट"

msgid "Discounts"
msgstr "छूट"

msgid "Marketing"
msgstr "मार्केटिंग"

msgid "General"
msgstr "सामान्य"

msgid "Plan"
msgstr "प्लान"

msgid "Billing"
msgstr "बिलिंग"

msgid "Users & permissions"
msgstr "उपयोगकर्ता और अनुमतियां"

msgid "Payments"
msgstr "भुगतान"

msgid "Checkout"
msgstr "चेकआउट"

msgid "Customer accounts"
msgstr "ग्राहक खाते"

msgid "Shipping & delivery"
msgstr "शिपिंग और वितरण"

msgid "Taxes & duties"
msgstr "कर और शुल्क"

msgid "Locations"
msgstr "स्थान"

msgid "Markets"
msgstr "बाजार"

msgid "Apps"
msgstr "ऐप्स"

msgid "Sales channels"
msgstr "बिक्री चैनल"

msgid "Domains"
msgstr "डोमेन"

msgid "Customer events"
msgstr "ग्राहक घटनाएं"

msgid "Notifications"
msgstr "सूचनाएं"

msgid "Metafields"
msgstr "मेटाफ़ील्ड"

msgid "Customers"
msgstr "ग्राहक"

msgid "Segments"
msgstr "खंड"

msgid "Companies"
msgstr "कंपनियां"

msgid "Search settings..."
msgstr "सेटिंग्स खोजें..."

msgid "Saved Successfully"
msgstr "सफलतापूर्वक सुरक्षित किया गया"

msgid "Action Failed"
msgstr "कार्रवाई विफल रही"

msgid "Attention"
msgstr "ध्यान दें"

msgid "Notification"
msgstr "सूचना"
"""

po_path = "C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem/locale/hi/LC_MESSAGES/django.po"
with open(po_path, "r", encoding="utf-8") as f:
    content = f.read()

lines_to_add = []
for block in new_entries.strip().split("\n\n"):
    if not block.strip():
        continue
    msgid_line = [l for l in block.splitlines() if l.startswith('msgid ')]
    if msgid_line:
        mid = msgid_line[0]
        if mid not in content:
            lines_to_add.append(block)

print(f"Adding {len(lines_to_add)} new translation blocks")
if lines_to_add:
    with open(po_path, "a", encoding="utf-8") as f:
        f.write("\n\n" + "\n\n".join(lines_to_add) + "\n")
print("Updated successfully!")

