import os

path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\templates\reports\profit_loss.html"
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

# Update action buttons with standard icons
text = text.replace(
    'data-export-name="profit_loss">Print</button>',
    'data-export-name="profit_loss"><i class="bi bi-printer me-1"></i>Print</button>'
)
text = text.replace(
    'data-export-name="profit_loss">Excel</button>',
    'data-export-name="profit_loss"><i class="bi bi-file-earmark-excel me-1"></i>Excel</button>'
)
text = text.replace(
    'data-export-table="#plTable">PDF</button>',
    'data-export-table="#plTable"><i class="bi bi-file-earmark-pdf me-1"></i>PDF</button>'
)
text = text.replace(
    '<button type="submit" class="btn btn-brand">Apply</button>',
    '<button type="submit" class="btn btn-brand"><i class="bi bi-funnel me-1"></i>Apply</button>'
)
text = text.replace(
    '<a href="{% url \'reports:profit_loss\' %}" class="btn btn-brand-outline">Reset</a>',
    '<a href="{% url \'reports:profit_loss\' %}" class="btn btn-brand-outline"><i class="bi bi-arrow-counterclockwise me-1"></i>Reset</a>'
)

# Make income/expense particulars link to reports if desired
text = text.replace(
    '<td class="fw-semibold">Income</td>',
    '<td class="fw-semibold"><a href="{% url \'reports:sales_report\' %}" class="text-decoration-none text-dark"><i class="bi bi-graph-up text-success me-1"></i>Income (Sales & Inflows)</a></td>'
)
text = text.replace(
    '<td class="fw-semibold">Expense</td>',
    '<td class="fw-semibold"><a href="{% url \'reports:purchase_report\' %}" class="text-decoration-none text-dark"><i class="bi bi-cart-x text-danger me-1"></i>Expense (Purchases & Outflows)</a></td>'
)

with open(path, "w", encoding="utf-8") as f:
    f.write(text)

print("Standardized profit_loss.html")

