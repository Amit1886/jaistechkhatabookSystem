import os

# Update journal_voucher_list.html
jv_path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\templates\ledger\journal_voucher_list.html"
with open(jv_path, "r", encoding="utf-8") as f:
    jv_text = f.read()

jv_text = jv_text.replace(
    '<a href="{% url \'ledger:journal_voucher_create\' %}" class="btn btn-brand">New Voucher</a>',
    '<a href="{% url \'ledger:journal_voucher_create\' %}" class="btn btn-brand"><i class="bi bi-plus-lg me-1"></i>New Voucher</a>'
)
jv_text = jv_text.replace(
    'data-export="excel" data-export-table="#jvTable" data-export-name="journal_vouchers">CSV</button>',
    'data-export="excel" data-export-table="#jvTable" data-export-name="journal_vouchers"><i class="bi bi-file-earmark-excel me-1"></i>CSV</button>'
)
jv_text = jv_text.replace(
    'data-export="print" data-export-table="#jvTable" data-export-name="journal_vouchers">Print</button>',
    'data-export="print" data-export-table="#jvTable" data-export-name="journal_vouchers"><i class="bi bi-printer me-1"></i>Print</button>'
)

with open(jv_path, "w", encoding="utf-8") as f:
    f.write(jv_text)

print("Standardized journal_voucher_list.html")

