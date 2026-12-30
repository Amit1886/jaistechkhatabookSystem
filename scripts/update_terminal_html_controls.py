import os

terminal_path = os.path.join(os.path.dirname(__file__), "..", "templates", "pos", "terminal.html")

with open(terminal_path, "r", encoding="utf-8") as f:
    text = f.read()

target = """<div class="pos-shell" data-pos-shell>"""

replacement = """<div class="pos-shell" data-pos-shell data-terminal-id="{{ terminal_id|default:'' }}" data-terminal-name="{{ terminal.name|default:'Default Counter' }}">"""

target_scan_row = """      <div class="pos-scan-row">
        <input id="barcode-input" class="pos-scan-input" autocomplete="off" placeholder="Scan barcode, QR, SKU or product name">
        <button class="pos-primary" type="button" id="pos-search-btn">Search</button>
      </div>"""

replacement_scan_row = """      <div class="pos-scan-row">
        <input id="barcode-input" class="pos-scan-input" autocomplete="off" placeholder="Scan barcode, QR, SKU or product name (Auto-Add ON)">
        <button class="pos-primary" type="button" id="pos-search-btn">Search / Add</button>
        <button class="pos-chip fw-bold" type="button" id="pos-toggle-autoadd" title="Toggle Auto-Add Mode" style="min-width: 110px;">
          <span id="pos-autoadd-status">⚡ Auto-Add ON</span>
        </button>
      </div>"""

assert target in text, "Target pos-shell not found"
assert target_scan_row in text, "Target pos-scan-row not found"

text = text.replace(target, replacement, 1)
text = text.replace(target_scan_row, replacement_scan_row, 1)

with open(terminal_path, "w", encoding="utf-8") as f:
    f.write(text)

print("Updated terminal.html with data-terminal-id and Auto-Add button!")

