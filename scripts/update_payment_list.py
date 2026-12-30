import os

# 1. Update payment_list.html
pay_path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\commerce\templates\commerce\payment_list.html"
with open(pay_path, "r", encoding="utf-8") as f:
    pay_text = f.read()

pay_text = pay_text.replace(
    '<a href="{% url \'commerce:add_payment\' %}" class="btn btn-brand">Add Payment</a>',
    '<a href="{% url \'commerce:add_payment\' %}" class="btn btn-brand"><i class="bi bi-plus-lg me-1"></i>Add Payment</a>'
)
pay_text = pay_text.replace(
    '<a href="{% url \'commerce:payment_bulk_upload\' %}" class="btn btn-brand-outline">Bulk Upload</a>',
    '<a href="{% url \'commerce:payment_bulk_upload\' %}" class="btn btn-brand-outline"><i class="bi bi-upload me-1"></i>Bulk Upload</a>'
)
pay_text = pay_text.replace(
    'data-export="print" data-export-table="#paymentTable" data-export-name="payments">Print</button>',
    'data-export="print" data-export-table="#paymentTable" data-export-name="payments"><i class="bi bi-printer me-1"></i>Print</button>'
)
pay_text = pay_text.replace(
    'data-export="excel" data-export-table="#paymentTable" data-export-name="payments">CSV</button>',
    'data-export="excel" data-export-table="#paymentTable" data-export-name="payments"><i class="bi bi-file-earmark-excel me-1"></i>CSV</button>'
)
pay_text = pay_text.replace(
    'data-export="pdf" data-export-table="#paymentTable">PDF</button>',
    'data-export="pdf" data-export-table="#paymentTable"><i class="bi bi-file-earmark-pdf me-1"></i>PDF</button>'
)
pay_text = pay_text.replace(
    '<button type="submit" class="btn btn-brand">Apply</button>',
    '<button type="submit" class="btn btn-brand"><i class="bi bi-funnel me-1"></i>Apply</button>'
)
pay_text = pay_text.replace(
    '<button type="button" class="btn btn-brand-outline" data-ajax-reset>Reset</button>',
    '<button type="button" class="btn btn-brand-outline" data-ajax-reset><i class="bi bi-arrow-counterclockwise me-1"></i>Reset</button>'
)
with open(pay_path, "w", encoding="utf-8") as f:
    f.write(pay_text)

# 2. Update payment_list_rows.html
rows_path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\commerce\templates\commerce\partials\payment_list_rows.html"
with open(rows_path, "r", encoding="utf-8") as f:
    rows_text = f.read()

# Make Invoice, Order, and Party clickable
rows_text = rows_text.replace(
    '<td>{{ payment.invoice.number }}</td>',
    '''<td>
    {% if payment.invoice %}
      <a href="{% url 'commerce:invoice_view' payment.invoice.id %}" class="fw-semibold text-decoration-none text-brand">
        {{ payment.invoice.number }}
      </a>
    {% else %}
      <span class="text-muted">-</span>
    {% endif %}
  </td>'''
)
rows_text = rows_text.replace(
    '<td>#{{ payment.invoice.order.id }}</td>',
    '''<td>
    {% if payment.invoice.order %}
      <a href="{% url 'commerce:order_detail' payment.invoice.order.id %}" class="text-decoration-none fw-semibold">
        #{{ payment.invoice.order.id }}
      </a>
    {% else %}
      <span class="text-muted">-</span>
    {% endif %}
  </td>'''
)
rows_text = rows_text.replace(
    '<td>{{ payment.invoice.order.party.name }}</td>',
    '''<td>
    {% if payment.invoice.order.party %}
      <a href="{% url 'khataapp:party_view' payment.invoice.order.party.id %}" class="text-decoration-none text-dark fw-semibold">
        <i class="bi bi-person me-1 text-muted"></i>{{ payment.invoice.order.party.name }}
      </a>
    {% else %}
      <span class="text-muted">-</span>
    {% endif %}
  </td>'''
)

# Standardize dropdown actions with icons
rows_text = rows_text.replace(
    '<li><a class="dropdown-item" href="{% url \'commerce:payment_view\' payment.id %}">View</a></li>',
    '<li><a class="dropdown-item" href="{% url \'commerce:payment_view\' payment.id %}"><i class="bi bi-eye me-2 text-primary"></i>View Payment</a></li>'
)
rows_text = rows_text.replace(
    '<li><a class="dropdown-item" href="{% url \'ledger:receipt\' %}?reference_type=commerce.Payment&reference_id={{ payment.id }}" target="_blank" rel="noopener">Receipt</a></li>',
    '<li><a class="dropdown-item" href="{% url \'ledger:receipt\' %}?reference_type=commerce.Payment&reference_id={{ payment.id }}" target="_blank" rel="noopener"><i class="bi bi-receipt me-2 text-info"></i>Receipt</a></li>'
)
rows_text = rows_text.replace(
    '<li><a class="dropdown-item" href="{% url \'commerce:payment_edit\' payment.id %}">Edit</a></li>',
    '<li><a class="dropdown-item" href="{% url \'commerce:payment_edit\' payment.id %}"><i class="bi bi-pencil me-2 text-secondary"></i>Edit Payment</a></li>'
)
rows_text = rows_text.replace(
    '<button type="submit" class="dropdown-item text-danger">Delete</button>',
    '<button type="submit" class="dropdown-item text-danger"><i class="bi bi-trash me-2"></i>Delete Payment</button>'
)

with open(rows_path, "w", encoding="utf-8") as f:
    f.write(rows_text)

print("Standardized payment templates")

