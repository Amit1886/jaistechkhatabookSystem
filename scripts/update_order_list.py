import os

# 1. Update order_list_page.html
ord_path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\commerce\templates\commerce\partials\order_list_page.html"
with open(ord_path, "r", encoding="utf-8") as f:
    ord_text = f.read()

ord_text = ord_text.replace(
    '<a href="{% url \'commerce:add_order\' %}" class="btn btn-brand">Add Order</a>',
    '<a href="{% url \'commerce:add_order\' %}" class="btn btn-brand"><i class="bi bi-plus-lg me-1"></i>Add Order</a>'
)
ord_text = ord_text.replace(
    '<a href="{% url \'commerce:sales_voucher_create\' %}" class="btn btn-brand-outline">Create Voucher</a>',
    '<a href="{% url \'commerce:sales_voucher_create\' %}" class="btn btn-brand-outline"><i class="bi bi-file-earmark-plus me-1"></i>Create Voucher</a>'
)
ord_text = ord_text.replace(
    '<a href="{% url \'commerce:sales_voucher_quick_create\' %}" class="btn btn-brand-outline">Voucher Entry</a>',
    '<a href="{% url \'commerce:sales_voucher_quick_create\' %}" class="btn btn-brand-outline"><i class="bi bi-lightning-charge me-1"></i>Voucher Entry</a>'
)
ord_text = ord_text.replace(
    'data-export="print" data-export-table="#orderTable" data-export-name="orders">Print</button>',
    'data-export="print" data-export-table="#orderTable" data-export-name="orders"><i class="bi bi-printer me-1"></i>Print</button>'
)
ord_text = ord_text.replace(
    'data-export="excel" data-export-table="#orderTable" data-export-name="orders">Excel</button>',
    'data-export="excel" data-export-table="#orderTable" data-export-name="orders"><i class="bi bi-file-earmark-excel me-1"></i>Excel</button>'
)
ord_text = ord_text.replace(
    'data-export="pdf" data-export-table="#orderTable">PDF</button>',
    'data-export="pdf" data-export-table="#orderTable"><i class="bi bi-file-earmark-pdf me-1"></i>PDF</button>'
)
ord_text = ord_text.replace(
    '<button type="submit" class="btn btn-brand">Apply</button>',
    '<button type="submit" class="btn btn-brand"><i class="bi bi-funnel me-1"></i>Apply</button>'
)
ord_text = ord_text.replace(
    '<button type="button" class="btn btn-brand-outline" data-ajax-reset>Reset</button>',
    '<button type="button" class="btn btn-brand-outline" data-ajax-reset><i class="bi bi-arrow-counterclockwise me-1"></i>Reset</button>'
)
with open(ord_path, "w", encoding="utf-8") as f:
    f.write(ord_text)

# 2. Update order_list_rows.html
rows_path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\commerce\templates\commerce\partials\order_list_rows.html"
with open(rows_path, "r", encoding="utf-8") as f:
    rows_text = f.read()

# Make party clickable
rows_text = rows_text.replace(
    '''  <td class="fw-semibold">
    {{ o.party.name }}
    {% if o.order_source %}
      <div class="text-muted small">{{ o.order_source }}</div>
    {% endif %}
  </td>''',
    '''  <td class="fw-semibold">
    {% if o.party %}
      <a href="{% url 'khataapp:party_view' o.party.id %}" class="text-decoration-none text-dark fw-semibold">
        <i class="bi bi-person me-1 text-muted"></i>{{ o.party.name }}
      </a>
    {% else %}
      <span class="text-muted">-</span>
    {% endif %}
    {% if o.order_source %}
      <div class="text-muted small">{{ o.order_source }}</div>
    {% endif %}
  </td>'''
)

# Standardize dropdown actions with icons
rows_text = rows_text.replace(
    '<li><a class="dropdown-item" href="{% url \'commerce:view_order\' o.id %}">View</a></li>',
    '<li><a class="dropdown-item" href="{% url \'commerce:view_order\' o.id %}"><i class="bi bi-eye me-2 text-primary"></i>View Order</a></li>'
)
rows_text = rows_text.replace(
    '<li><a class="dropdown-item" href="{% url \'commerce:order_detail\' o.id %}">Details</a></li>',
    '<li><a class="dropdown-item" href="{% url \'commerce:order_detail\' o.id %}"><i class="bi bi-card-checklist me-2 text-secondary"></i>Full Details</a></li>'
)
rows_text = rows_text.replace(
    '<li><a class="dropdown-item" href="{% url \'commerce:sales_voucher_create\' %}?order_id={{ o.id }}">Create Voucher</a></li>',
    '<li><a class="dropdown-item" href="{% url \'commerce:sales_voucher_create\' %}?order_id={{ o.id }}"><i class="bi bi-file-earmark-plus me-2 text-info"></i>Create Voucher</a></li>'
)
rows_text = rows_text.replace(
    '<li><a class="dropdown-item" href="{% url \'commerce:add_invoice\' %}?order={{ o.id }}">Create Invoice</a></li>',
    '<li><a class="dropdown-item" href="{% url \'commerce:add_invoice\' %}?order={{ o.id }}"><i class="bi bi-receipt me-2 text-success"></i>Create Invoice</a></li>'
)
rows_text = rows_text.replace(
    'href="{% url \'commerce:order_action\' o.id \'accept\' %}">Accept</a>',
    'href="{% url \'commerce:order_action\' o.id \'accept\' %}"><i class="bi bi-check-circle me-2"></i>Accept Order</a>'
)
rows_text = rows_text.replace(
    'href="{% url \'commerce:order_action\' o.id \'reject\' %}">Reject</a>',
    'href="{% url \'commerce:order_action\' o.id \'reject\' %}"><i class="bi bi-x-circle me-2"></i>Reject Order</a>'
)

with open(rows_path, "w", encoding="utf-8") as f:
    f.write(rows_text)

print("Standardized order templates")
