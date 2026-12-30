import os

path_pl = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\accounts\templates\accounts\party_ledger.html"
with open(path_pl, "r", encoding="utf-8") as f:
    text_pl = f.read()

old_pl_cards = """      <div class="row g-3 px-3 py-3">
        <div class="col-md-4">
          <div class="card border-0 shadow-sm h-100">
            <div class="card-body">
              <div class="small text-muted">Total Credit</div>
              <div class="fw-bold fs-4 text-success">₹{{ total_credit|floatformat:2 }}</div>
            </div>
          </div>
        </div>
        <div class="col-md-4">
          <div class="card border-0 shadow-sm h-100">
            <div class="card-body">
              <div class="small text-muted">Total Debit</div>
              <div class="fw-bold fs-4 text-danger">₹{{ total_debit|floatformat:2 }}</div>
            </div>
          </div>
        </div>
        <div class="col-md-4">
          <div class="card border-0 shadow-sm h-100">
            <div class="card-body">
              <div class="small text-muted">Balance</div>
              <div class="fw-bold fs-4 text-purple">₹{{ balance|floatformat:2 }}</div>
            </div>
          </div>
        </div>
      </div>"""

new_pl_cards = """      <div class="ds-metric-grid">
        <div class="ds-metric-card">
          <div class="label">Total Credit (Received)</div>
          <div class="value text-success">₹{{ total_credit|floatformat:2 }}</div>
          <div class="text-muted small">Inflow &amp; Payments</div>
        </div>
        <div class="ds-metric-card">
          <div class="label">Total Debit (Given)</div>
          <div class="value text-danger">₹{{ total_debit|floatformat:2 }}</div>
          <div class="text-muted small">Outflow &amp; Vouchers</div>
        </div>
        <div class="ds-metric-card">
          <div class="label">Closing Net Balance</div>
          <div class="value fw-bold {% if balance > 0 %}text-danger{% elif balance < 0 %}text-success{% else %}text-primary{% endif %}">₹{{ balance|floatformat:2 }}</div>
          <div class="text-muted small">{% if balance > 0 %}Receivable (Dr){% elif balance < 0 %}Payable (Cr){% else %}Settled{% endif %}</div>
        </div>
      </div>"""

assert old_pl_cards in text_pl, "old_pl_cards not found"
text_pl = text_pl.replace(old_pl_cards, new_pl_cards)
with open(path_pl, "w", encoding="utf-8") as f:
    f.write(text_pl)
print("Updated accounts/party_ledger.html to ds-metric-grid!")

path_ll = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\accounts\templates\accounts\ledger_list.html"
with open(path_ll, "r", encoding="utf-8") as f:
    text_ll = f.read()

old_ll_cards = """      <div class="row g-3 px-3 py-3">
        <div class="col-md-4">
          <div class="card border-0 shadow-sm h-100">
            <div class="card-body">
              <div class="small text-muted">Total Debit</div>
              <div class="fw-bold fs-4 text-danger">₹{{ totals.total_debit|floatformat:2 }}</div>
            </div>
          </div>
        </div>
        <div class="col-md-4">
          <div class="card border-0 shadow-sm h-100">
            <div class="card-body">
              <div class="small text-muted">Total Credit</div>
              <div class="fw-bold fs-4 text-success">₹{{ totals.total_credit|floatformat:2 }}</div>
            </div>
          </div>
        </div>
        <div class="col-md-4">
          <div class="card border-0 shadow-sm h-100">
            <div class="card-body">
              <div class="small text-muted">Closing Balance</div>
              <div class="fw-bold fs-4 text-purple">₹{{ closing_balance_abs|default:closing_balance|floatformat:2 }}{% if closing_balance_kind %}<span class="small text-muted ms-1">{{ closing_balance_kind }}</span>{% endif %}</div>
            </div>
          </div>
        </div>
      </div>"""

new_ll_cards = """      <div class="ds-metric-grid">
        <div class="ds-metric-card">
          <div class="label">Total Debit</div>
          <div class="value text-danger">₹{{ totals.total_debit|floatformat:2 }}</div>
          <div class="text-muted small">Period Debit Entries</div>
        </div>
        <div class="ds-metric-card">
          <div class="label">Total Credit</div>
          <div class="value text-success">₹{{ totals.total_credit|floatformat:2 }}</div>
          <div class="text-muted small">Period Credit Entries</div>
        </div>
        <div class="ds-metric-card">
          <div class="label">Closing Balance</div>
          <div class="value fw-bold text-primary">₹{{ closing_balance_abs|default:closing_balance|floatformat:2 }}{% if closing_balance_kind %}<span class="small text-muted ms-1">({{ closing_balance_kind }})</span>{% endif %}</div>
          <div class="text-muted small">Net Position</div>
        </div>
      </div>"""

assert old_ll_cards in text_ll, "old_ll_cards not found"
text_ll = text_ll.replace(old_ll_cards, new_ll_cards)
with open(path_ll, "w", encoding="utf-8") as f:
    f.write(text_ll)
print("Updated accounts/ledger_list.html to ds-metric-grid!")

