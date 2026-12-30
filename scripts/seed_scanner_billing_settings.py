import django
django.setup()

from core_settings.models import SettingCategory, SettingDefinition

cat = SettingCategory.objects.get(slug="scanner_barcode")

NEW_DEFINITIONS = [
    {
        "key": "scanner_billing_enabled",
        "label": "Enable Barcode Scanner Billing",
        "help_text": "Toggle keyboard-wedge hardware barcode scanner mode in Sales Voucher Entry.",
        "data_type": "boolean",
        "default_value": False,
        "options": {},
        "scope": "company",
        "sort_order": 10,
    },
    {
        "key": "default_billing_mode",
        "label": "Default Billing Mode",
        "help_text": "Select initial active mode on opening Sales Voucher Entry (manual or scanner).",
        "data_type": "select",
        "default_value": "manual",
        "options": {"choices": [["manual", "Manual Entry"], ["scanner", "Barcode Scanner"]]},
        "scope": "company",
        "sort_order": 11,
    },
    {
        "key": "scanner_auto_increment_duplicate",
        "label": "Auto-increment duplicate scan quantity",
        "help_text": "When the same barcode is scanned multiple times, increment line item quantity automatically.",
        "data_type": "boolean",
        "default_value": True,
        "options": {},
        "scope": "company",
        "sort_order": 12,
    },
    {
        "key": "scanner_auto_focus_input",
        "label": "Auto-focus scanner input after add",
        "help_text": "Automatically refocus the barcode scanner input after processing each item scan.",
        "data_type": "boolean",
        "default_value": True,
        "options": {},
        "scope": "company",
        "sort_order": 13,
    },
    {
        "key": "scanner_debounce_ms",
        "label": "Scanner input delay/debounce (ms)",
        "help_text": "Inter-character delay threshold in milliseconds to distinguish scanner input from typing.",
        "data_type": "number",
        "default_value": 50,
        "options": {"min": 20, "max": 500},
        "scope": "company",
        "sort_order": 14,
    },
    {
        "key": "scanner_sound_feedback",
        "label": "Enable sound feedback",
        "help_text": "Play beep sound on successful barcode scan or distinct tone on unrecognized barcode.",
        "data_type": "boolean",
        "default_value": True,
        "options": {},
        "scope": "company",
        "sort_order": 15,
    },
    {
        "key": "scanner_low_stock_warning",
        "label": "Enable low-stock warnings",
        "help_text": "Alert cashier with non-blocking warning notification when item scanned is at or below minimum stock.",
        "data_type": "boolean",
        "default_value": True,
        "options": {},
        "scope": "company",
        "sort_order": 16,
    },
    {
        "key": "quick_checkout_enabled",
        "label": "Enable quick checkout interface",
        "help_text": "Show Quick Checkout bar and Fast Payment interface in Sales Voucher Entry.",
        "data_type": "boolean",
        "default_value": True,
        "options": {},
        "scope": "company",
        "sort_order": 17,
    },
    {
        "key": "save_and_print_shortcut",
        "label": "Enable Save & Print shortcut (F6)",
        "help_text": "Enable F6 keyboard shortcut for atomic voucher save followed by receipt print.",
        "data_type": "boolean",
        "default_value": True,
        "options": {},
        "scope": "company",
        "sort_order": 18,
    },
    {
        "key": "auto_payment_window_after_save",
        "label": "Enable automatic payment window after saving",
        "help_text": "Automatically open Quick Payment modal immediately after saving an unpaid sales voucher.",
        "data_type": "boolean",
        "default_value": False,
        "options": {},
        "scope": "company",
        "sort_order": 19,
    },
]

created_count = 0
for d in NEW_DEFINITIONS:
    obj, created = SettingDefinition.objects.update_or_create(
        category=cat,
        key=d["key"],
        defaults=d
    )
    if created:
        created_count += 1
        print(f"Created: {d['key']}")
    else:
        print(f"Updated: {d['key']}")

print(f"Successfully processed {len(NEW_DEFINITIONS)} definitions (created: {created_count}).")

