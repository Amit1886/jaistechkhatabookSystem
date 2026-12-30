import os

# 1. Update invoice_list.html
inv_path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\commerce\templates\commerce\invoice_list.html"
with open(inv_path, "r", encoding="utf-8") as f:
    inv_text = f.read()

inv_text = inv_text.replace(
    '<a href="{% url \'commerce:add_invoice\' %}" class="btn btn-brand">Create Invoice</a>',
    '<a href="{% url \'commerce:add_invoice\' %}" class="btn btn-brand"><i class="bi bi-plus-lg me-1"></i>Create Invoice</a>'
)
inv_text = inv_text.replace(
    'data-export="print" data-export-table="#invoiceTable" data-export-name="invoices">Print</button>',
    'data-export="print" data-export-table="#invoiceTable" data-export-name="invoices"><i class="bi bi-printer me-1"></i>Print</button>'
)
inv_text = inv_text.replace(
    'data-export="excel" data-export-table="#invoiceTable" data-export-name="invoices">CSV</button>',
    'data-export="excel" data-export-table="#invoiceTable" data-export-name="invoices"><i class="bi bi-file-earmark-excel me-1"></i>CSV</button>'
)
inv_text = inv_text.replace(
    'data-export="pdf" data-export-table="#invoiceTable">PDF</button>',
    'data-export="pdf" data-export-table="#invoiceTable"><i class="bi bi-file-earmark-pdf me-1"></i>PDF</button>'
)
inv_text = inv_text.replace(
    '<button type="submit" class="btn btn-brand">Apply</button>',
    '<button type="submit" class="btn btn-brand"><i class="bi bi-funnel me-1"></i>Apply</button>'
)
inv_text = inv_text.replace(
    '<button type="button" class="btn btn-brand-outline" data-ajax-reset>Reset</button>',
    '<button type="button" class="btn btn-brand-outline" data-ajax-reset><i class="bi bi-arrow-counterclockwise me-1"></i>Reset</button>'
)
with open(inv_path, "w", encoding="utf-8") as f:
    f.write(inv_text)

# 2. Update invoice_list_rows.html
rows_path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\commerce\templates\commerce\partials\invoice_list_rows.html"
with open(rows_path, "r", encoding="utf-8") as f:
    rows_text = f.read()

# Make party clickable
rows_text = rows_text.replace(
    '<td>{{ inv.order.party.name|default:"-" }}</td>',
    '''<td>
    {% if inv.order.party %}
      <a href="{% url 'khataapp:party_view' inv.order.party.id %}" class="text-decoration-none text-dark fw-semibold">
        <i class="bi bi-person me-1 text-muted"></i>{{ inv.order.party.name }}
      </a>
    {% else %}
      <span class="text-muted">-</span>
    {% endif %}
  </td>'''
)

# Standardize dropdown actions with icons
rows_text = rows_text.replace(
    '<li><a class="dropdown-item" href="{% url \'commerce:invoice_view\' inv.id %}">View</a></li>',
    '<li><a class="dropdown-item" href="{% url \'commerce:invoice_view\' inv.id %}"><i class="bi bi-eye me-2 text-primary"></i>View Invoice</a></li>'
)
rows_text = rows_text.replace(
    '<li><a class="dropdown-item" href="{% url \'ledger:receipt\' %}?reference_type=commerce.Invoice&reference_id={{ inv.id }}" target="_blank" rel="noopener">Receipt</a></li>',
    '<li><a class="dropdown-item" href="{% url \'ledger:receipt\' %}?reference_type=commerce.Invoice&reference_id={{ inv.id }}" target="_blank" rel="noopener"><i class="bi bi-receipt me-2 text-info"></i>Receipt</a></li>'
)
rows_text = rows_text.replace(
    '<li><a class="dropdown-item" href="{% url \'commerce:add_payment\' %}?invoice_id={{ inv.id }}">Add Payment</a></li>',
    '<li><a class="dropdown-item" href="{% url \'commerce:add_payment\' %}?invoice_id={{ inv.id }}"><i class="bi bi-cash-stack me-2 text-success"></i>Add Payment</a></li>'
)

with open(rows_path, "w", encoding="utf-8") as f:
    f.write(rows_text)

print("Standardized invoice templates")

