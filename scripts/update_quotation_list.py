import os

# 1. Update quotation_list_page.html
q_path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\commerce\templates\commerce\partials\quotation_list_page.html"
with open(q_path, "r", encoding="utf-8") as f:
    q_text = f.read()

q_text = q_text.replace(
    '<a href="{% url \'commerce:quotation_create\' %}" class="btn btn-brand">Add Quotation</a>',
    '<a href="{% url \'commerce:quotation_create\' %}" class="btn btn-brand"><i class="bi bi-plus-lg me-1"></i>Add Quotation</a>'
)
q_text = q_text.replace(
    '<a href="{% url \'commerce:order_list\' %}" class="btn btn-brand-outline">Orders</a>',
    '<a href="{% url \'commerce:order_list\' %}" class="btn btn-brand-outline"><i class="bi bi-bag-check me-1"></i>Orders</a>'
)
q_text = q_text.replace(
    'data-export="print" data-export-table="#quotationTable" data-export-name="quotations">Print</button>',
    'data-export="print" data-export-table="#quotationTable" data-export-name="quotations"><i class="bi bi-printer me-1"></i>Print</button>'
)
q_text = q_text.replace(
    'data-export="excel" data-export-table="#quotationTable" data-export-name="quotations">Excel</button>',
    'data-export="excel" data-export-table="#quotationTable" data-export-name="quotations"><i class="bi bi-file-earmark-excel me-1"></i>Excel</button>'
)
q_text = q_text.replace(
    'data-export="pdf" data-export-table="#quotationTable">PDF</button>',
    'data-export="pdf" data-export-table="#quotationTable"><i class="bi bi-file-earmark-pdf me-1"></i>PDF</button>'
)
q_text = q_text.replace(
    '<button type="submit" class="btn btn-brand">Apply</button>',
    '<button type="submit" class="btn btn-brand"><i class="bi bi-funnel me-1"></i>Apply</button>'
)
q_text = q_text.replace(
    '<button type="button" class="btn btn-brand-outline" data-ajax-reset>Reset</button>',
    '<button type="button" class="btn btn-brand-outline" data-ajax-reset><i class="bi bi-arrow-counterclockwise me-1"></i>Reset</button>'
)
with open(q_path, "w", encoding="utf-8") as f:
    f.write(q_text)

# 2. Update quotation_list_rows.html
rows_path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\commerce\templates\commerce\partials\quotation_list_rows.html"
with open(rows_path, "r", encoding="utf-8") as f:
    rows_text = f.read()

# Make party clickable
rows_text = rows_text.replace(
    '<td>{{ q.party.name }}</td>',
    '''<td>
    {% if q.party %}
      <a href="{% url 'khataapp:party_view' q.party.id %}" class="text-decoration-none text-dark fw-semibold">
        <i class="bi bi-person me-1 text-muted"></i>{{ q.party.name }}
      </a>
    {% else %}
      <span class="text-muted">-</span>
    {% endif %}
  </td>'''
)

# Standardize dropdown actions with icons
rows_text = rows_text.replace(
    '<li><a class="dropdown-item" href="{% url \'commerce:quotation_detail\' q.id %}">View</a></li>',
    '<li><a class="dropdown-item" href="{% url \'commerce:quotation_detail\' q.id %}"><i class="bi bi-eye me-2 text-primary"></i>View Quotation</a></li>'
)
rows_text = rows_text.replace(
    '<li><a class="dropdown-item" href="{% url \'commerce:quotation_edit\' q.id %}">Edit</a></li>',
    '<li><a class="dropdown-item" href="{% url \'commerce:quotation_edit\' q.id %}"><i class="bi bi-pencil me-2 text-secondary"></i>Edit Quotation</a></li>'
)
rows_text = rows_text.replace(
    'href="{% url \'commerce:quotation_action\' q.id \'verify\' %}">Verify</a>',
    'href="{% url \'commerce:quotation_action\' q.id \'verify\' %}"><i class="bi bi-shield-check me-2"></i>Verify</a>'
)
rows_text = rows_text.replace(
    'href="{% url \'commerce:quotation_action\' q.id \'approve\' %}">Approve</a>',
    'href="{% url \'commerce:quotation_action\' q.id \'approve\' %}"><i class="bi bi-check-circle me-2"></i>Approve</a>'
)
rows_text = rows_text.replace(
    'href="{% url \'commerce:quotation_action\' q.id \'reject\' %}">Reject</a>',
    'href="{% url \'commerce:quotation_action\' q.id \'reject\' %}"><i class="bi bi-x-circle me-2"></i>Reject</a>'
)
rows_text = rows_text.replace(
    'href="{% url \'commerce:quotation_action\' q.id \'convert\' %}">Convert to Order</a>',
    'href="{% url \'commerce:quotation_action\' q.id \'convert\' %}"><i class="bi bi-cart-check me-2"></i>Convert to Order</a>'
)

with open(rows_path, "w", encoding="utf-8") as f:
    f.write(rows_text)

print("Standardized quotation templates")

