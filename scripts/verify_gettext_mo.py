import gettext
import os

locales = ["hi", "mr", "gu"]
for lang in locales:
    mo_path = os.path.join("locale", lang, "LC_MESSAGES", "django.mo")
    with open(mo_path, "rb") as fp:
        t = gettext.GNUTranslations(fp)
    print(f"[{lang.upper()}] Standard gettext loading verified:")
    print("  'Sales Voucher' ->", t.gettext("Sales Voucher"))
    print("  'Quantity' ->", t.gettext("Quantity"))
    print("  'Tender amount' ->", t.gettext("Tender amount"))
    print("  'Line discount' ->", t.gettext("Line discount"))
    print("  'Total' ->", t.gettext("Total"))

