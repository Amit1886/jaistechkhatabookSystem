import os

# 1. Update party_list.html
party_path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\khataapp\templates\khataapp\party_list.html"
with open(party_path, "r", encoding="utf-8") as f:
    party_text = f.read()

party_text = party_text.replace(
    '<a href="{% url \'khataapp:add_party\' %}" class="btn btn-brand">Add Party</a>',
    '<a href="{% url \'khataapp:add_party\' %}" class="btn btn-brand"><i class="bi bi-person-plus me-1"></i>Add Party</a>'
)
party_text = party_text.replace(
    '<a href="{% url \'khataapp:add_customer\' %}" class="btn btn-brand-outline">Add Customer</a>',
    '<a href="{% url \'khataapp:add_customer\' %}" class="btn btn-brand-outline"><i class="bi bi-person-check me-1"></i>Add Customer</a>'
)
party_text = party_text.replace(
    '<a href="{% url \'khataapp:add_supplier\' %}" class="btn btn-brand-outline">Add Supplier</a>',
    '<a href="{% url \'khataapp:add_supplier\' %}" class="btn btn-brand-outline"><i class="bi bi-truck me-1"></i>Add Supplier</a>'
)
party_text = party_text.replace(
    '<a href="{% url \'khataapp:party_bulk_upload\' %}" class="btn btn-brand-outline">Bulk Upload</a>',
    '<a href="{% url \'khataapp:party_bulk_upload\' %}" class="btn btn-brand-outline"><i class="bi bi-upload me-1"></i>Bulk Upload</a>'
)
party_text = party_text.replace(
    'data-export="print" data-export-table="#partyTable" data-export-name="party_list">Print</button>',
    'data-export="print" data-export-table="#partyTable" data-export-name="party_list"><i class="bi bi-printer me-1"></i>Print</button>'
)
party_text = party_text.replace(
    'data-export="excel" data-export-table="#partyTable" data-export-name="party_list">CSV</button>',
    'data-export="excel" data-export-table="#partyTable" data-export-name="party_list"><i class="bi bi-file-earmark-excel me-1"></i>CSV</button>'
)
party_text = party_text.replace(
    'data-export="pdf" data-export-table="#partyTable">PDF</button>',
    'data-export="pdf" data-export-table="#partyTable"><i class="bi bi-file-earmark-pdf me-1"></i>PDF</button>'
)
party_text = party_text.replace(
    '<button type="submit" class="btn btn-brand">Apply</button>',
    '<button type="submit" class="btn btn-brand"><i class="bi bi-funnel me-1"></i>Apply</button>'
)
party_text = party_text.replace(
    '<button type="button" class="btn btn-brand-outline" data-ajax-reset>Reset</button>',
    '<button type="button" class="btn btn-brand-outline" data-ajax-reset><i class="bi bi-arrow-counterclockwise me-1"></i>Reset</button>'
)
with open(party_path, "w", encoding="utf-8") as f:
    f.write(party_text)

# 2. Update party_list_rows.html
rows_path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\khataapp\templates\khataapp\partials\party_list_rows.html"
with open(rows_path, "r", encoding="utf-8") as f:
    rows_text = f.read()

# Make party name link stand out with icon
rows_text = rows_text.replace(
    '<td class="fw-semibold"><a href="{% url \'khataapp:party_view\' party.id %}" class="text-decoration-none text-dark">{{ party.name }}</a></td>',
    '<td class="fw-semibold"><a href="{% url \'khataapp:party_view\' party.id %}" class="text-decoration-none text-dark"><i class="bi bi-person-fill text-muted me-1"></i>{{ party.name }}</a></td>'
)

# Standardize dropdown actions with icons
rows_text = rows_text.replace(
    '<li><a class="dropdown-item" href="{% url \'khataapp:party_view\' party.id %}">View</a></li>',
    '<li><a class="dropdown-item" href="{% url \'khataapp:party_view\' party.id %}"><i class="bi bi-eye me-2 text-primary"></i>View Party</a></li>'
)
rows_text = rows_text.replace(
    '<li><a class="dropdown-item" href="{% url \'khataapp:edit_party\' party.id %}">Edit</a></li>',
    '<li><a class="dropdown-item" href="{% url \'khataapp:edit_party\' party.id %}"><i class="bi bi-pencil me-2 text-secondary"></i>Edit Party</a></li>'
)
rows_text = rows_text.replace(
    '<li><a class="dropdown-item" href="{% url \'commerce:sales_voucher_quick_create\' %}?party={{ party.id }}">Create Voucher</a></li>',
    '<li><a class="dropdown-item" href="{% url \'commerce:sales_voucher_quick_create\' %}?party={{ party.id }}"><i class="bi bi-lightning-charge me-2 text-info"></i>Create Voucher</a></li>'
)
rows_text = rows_text.replace(
    '<li><a class="dropdown-item" href="{% url \'accounts:party_ledger\' party.id %}">Ledger</a></li>',
    '<li><a class="dropdown-item" href="{% url \'accounts:party_ledger\' party.id %}"><i class="bi bi-journal-text me-2 text-purple"></i>Party Ledger</a></li>'
)
rows_text = rows_text.replace(
    '<button type="submit" class="dropdown-item text-danger">Delete</button>',
    '<button type="submit" class="dropdown-item text-danger"><i class="bi bi-trash me-2"></i>Delete Party</button>'
)

with open(rows_path, "w", encoding="utf-8") as f:
    f.write(rows_text)

print("Standardized party templates")

