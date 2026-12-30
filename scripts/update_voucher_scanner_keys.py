import os

html_path = os.path.join(os.path.dirname(__file__), "..", "commerce", "templates", "commerce", "sales_voucher_quick_create.html")

with open(html_path, "r", encoding="utf-8") as f:
    text = f.read()

target = """  scannerInput?.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      handleBarcodeScan(scannerInput.value);
      scannerInput.value = "";
    }
  });"""

replacement = """  scannerInput?.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === "Tab") {
      e.preventDefault();
      handleBarcodeScan(scannerInput.value);
      scannerInput.value = "";
    }
  });"""

assert target in text, "Target scannerInput listener not found"
text = text.replace(target, replacement, 1)

with open(html_path, "w", encoding="utf-8") as f:
    f.write(text)

print("Updated sales_voucher_quick_create.html for scanner Tab/Enter key handling!")

