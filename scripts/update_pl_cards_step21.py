import os

path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\templates\reports\profit_loss.html"
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

card_grid = """      <!-- KPI Summary Cards -->
      <div class="ds-metric-grid">
        <div class="ds-metric-card">
          <div class="label">Total Revenue / Income</div>
          <div class="value text-success">&#8377; {{ income }}</div>
          <div class="text-muted small">Credit Sales &amp; Inflows</div>
        </div>
        <div class="ds-metric-card">
          <div class="label">Total Operating Expense</div>
          <div class="value text-danger">&#8377; {{ expense }}</div>
          <div class="text-muted small">Procurement &amp; Direct Costs</div>
        </div>
        <div class="ds-metric-card">
          <div class="label">Net Calculated Profit</div>
          <div class="value fw-bold {% if profit >= 0 %}text-success{% else %}text-danger{% endif %}">&#8377; {{ profit }}</div>
          <div class="text-muted small">{% if profit >= 0 %}Net Surplus (Profit){% else %}Net Deficit (Loss){% endif %}</div>
        </div>
      </div>
"""

if "ds-metric-grid" not in text:
    text = text.replace('<div class="ds-table-wrap">', card_grid + '\n      <div class="ds-table-wrap">')
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print("Added horizontal ds-metric-grid to profit_loss.html!")
else:
    print("ds-metric-grid already present in profit_loss.html")

