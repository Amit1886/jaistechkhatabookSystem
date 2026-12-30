import os

path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\khataapp\templates\khataapp\partials\transaction_list_rows.html"
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

# Make party name clickable to party_view
text = text.replace(
    '<td class="fw-semibold">{{ txn.party.name }}</td>',
    '<td class="fw-semibold"><a href="{% url \'khataapp:party_view\' txn.party.id %}" class="text-decoration-none text-dark"><i class="bi bi-person me-1 text-muted"></i>{{ txn.party.name }}</a></td>'
)

# Standardize dropdown actions with icons and accessible labels
text = text.replace(
    '<li><a class="dropdown-item" href="{% url \'khataapp:transaction_view\' txn.id %}">View</a></li>',
    '<li><a class="dropdown-item" href="{% url \'khataapp:transaction_view\' txn.id %}"><i class="bi bi-eye me-2 text-primary"></i>View Details</a></li>'
)
text = text.replace(
    '<li><a class="dropdown-item" href="{% url \'khataapp:transaction_edit\' txn.id %}">Edit</a></li>',
    '<li><a class="dropdown-item" href="{% url \'khataapp:transaction_edit\' txn.id %}"><i class="bi bi-pencil me-2 text-secondary"></i>Edit Entry</a></li>'
)
text = text.replace(
    '<button type="submit" class="dropdown-item text-danger">Delete</button>',
    '<button type="submit" class="dropdown-item text-danger"><i class="bi bi-trash me-2"></i>Delete Entry</button>'
)

with open(path, "w", encoding="utf-8") as f:
    f.write(text)

# Also update khataapp/transaction_list.html toolbar buttons with icons
top_path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\khataapp\templates\khataapp\transaction_list.html"
with open(top_path, "r", encoding="utf-8") as f:
    top_text = f.read()

top_text = top_text.replace(
    '<a href="{% url \'khataapp:add_transaction\' %}" class="btn btn-brand">Add Transaction</a>',
    '<a href="{% url \'khataapp:add_transaction\' %}" class="btn btn-brand"><i class="bi bi-plus-lg me-1"></i>Add Transaction</a>'
)
top_text = top_text.replace(
    '<a href="{% url \'khataapp:transaction_bulk_upload\' %}" class="btn btn-brand-outline">Bulk Upload</a>',
    '<a href="{% url \'khataapp:transaction_bulk_upload\' %}" class="btn btn-brand-outline"><i class="bi bi-upload me-1"></i>Bulk Upload</a>'
)
top_text = top_text.replace(
    'data-export="print" data-export-table="#txnTable" data-export-name="transactions">Print</button>',
    'data-export="print" data-export-table="#txnTable" data-export-name="transactions"><i class="bi bi-printer me-1"></i>Print</button>'
)
top_text = top_text.replace(
    'data-export="excel" data-export-table="#txnTable" data-export-name="transactions">CSV</button>',
    'data-export="excel" data-export-table="#txnTable" data-export-name="transactions"><i class="bi bi-file-earmark-excel me-1"></i>CSV</button>'
)
top_text = top_text.replace(
    'data-export="pdf" data-export-table="#txnTable">PDF</button>',
    'data-export="pdf" data-export-table="#txnTable"><i class="bi bi-file-earmark-pdf me-1"></i>PDF</button>'
)
top_text = top_text.replace(
    '<button type="submit" class="btn btn-brand">Apply</button>',
    '<button type="submit" class="btn btn-brand"><i class="bi bi-funnel me-1"></i>Apply</button>'
)
top_text = top_text.replace(
    '<button type="button" class="btn btn-brand-outline" data-ajax-reset>Reset</button>',
    '<button type="button" class="btn btn-brand-outline" data-ajax-reset><i class="bi bi-arrow-counterclockwise me-1"></i>Reset</button>'
)

with open(top_path, "w", encoding="utf-8") as f:
    f.write(top_text)

print("Standardized transaction_list templates")

