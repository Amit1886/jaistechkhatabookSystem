from pathlib import Path

report = Path(r"_RECOVERY_FROM_VSCODE_2026-09-14/PYC_BYTECODE_FORENSIC_REPORT.txt")
text = report.read_text(encoding="utf-8")

start_marker = "FILE: commerce/views.py"
end_marker = "FILE: commerce/models.py"

start = text.find(start_marker)
end = text.find(end_marker)

if start == -1 or end == -1:
    raise SystemExit("ERROR: commerce/views.py section नहीं मिला")

section = text[start:end]

targets = [
    "_order_access_q",
    "generate_unique_sku",
    "download_invoice",
    "QuotationCreateView",
    "QuotationListView",
    "QuotationUpdateView",
    "user_commerce_dashboard",
    "add_product",
    "product_list",
    "add_order",
    "_order_list_view",
    "SalesVoucherCreateView",
    "sales_voucher_create",
    "add_invoice",
    "add_payment",
    "whatsapp_order_inbox",
    "api_orders_live_feed",
    "api_dashboard_reorder_summary",
    "api_ai_reorder_plan",
]

lines = section.splitlines()
results = []

for i, line in enumerate(lines):
    if line.startswith("### "):
        name = line[4:].split(" |")[0].strip()

        if name in targets:
            results.append("")
            results.append("=" * 100)
            results.append(line)
            results.append("=" * 100)

            j = i + 1
            while j < len(lines) and not lines[j].startswith("### "):
                results.append(lines[j])
                j += 1

out = Path(r"_RECOVERY_FROM_VSCODE_2026-09-14/COMMERCE_TARGETS_FORENSIC.txt")
out.write_text("\n".join(results), encoding="utf-8")

print("DONE")
print("TARGETS FOUND:", sum(1 for x in results if x.startswith("### ")))
print("OUTPUT:", out)
print("SIZE:", out.stat().st_size)
