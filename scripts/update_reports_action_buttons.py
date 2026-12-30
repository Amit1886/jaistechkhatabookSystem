import os

replacements = {
    'templates/reports/all_transactions.html': (
        """                <div class="dropdown">
                  <button type="button" class="btn btn-brand-outline btn-sm dropdown-toggle" data-bs-toggle="dropdown"><i class="bi bi-three-dots-vertical me-1"></i>Actions</button>
                  <ul class="dropdown-menu dropdown-menu-end">
                    <li><a class="dropdown-item" href="{% url 'khataapp:transaction_view' t.id %}"><i class="bi bi-eye me-1 text-primary"></i>View</a></li>
                    <li><a class="dropdown-item" href="{% url 'khataapp:transaction_edit' t.id %}"><i class="bi bi-pencil me-1 text-secondary"></i>Edit</a></li>
                    <li><hr class="dropdown-divider"></li>
                    <li>
                      <form method="post" action="{% url 'khataapp:transaction_delete' t.id %}" onsubmit="return confirm('Delete this transaction?')" style="margin:0;">
                        {% csrf_token %}
                        <button type="submit" class="dropdown-item text-danger"><i class="bi bi-trash me-1"></i>Delete</button>
                      </form>
                    </li>
                  </ul>
                </div>""",
        """                <div class="action-icon-group">
                  <a href="{% url 'khataapp:transaction_view' t.id %}" class="btn btn-outline-primary btn-sm action-icon-btn" title="View Transaction" aria-label="View Transaction">
                    <i class="bi bi-eye"></i>
                  </a>
                  <a href="{% url 'khataapp:transaction_edit' t.id %}" class="btn btn-outline-secondary btn-sm action-icon-btn" title="Edit Transaction" aria-label="Edit Transaction">
                    <i class="bi bi-pencil"></i>
                  </a>
                  <form method="post" action="{% url 'khataapp:transaction_delete' t.id %}" onsubmit="return confirm('Delete this transaction?')" style="display:inline;margin:0;">
                    {% csrf_token %}
                    <button type="submit" class="btn btn-outline-danger btn-sm action-icon-btn" title="Delete Transaction" aria-label="Delete Transaction">
                      <i class="bi bi-trash"></i>
                    </button>
                  </form>
                </div>"""
    ),
    'templates/reports/cash_book.html': (
        """                <div class="dropdown">
                  <button type="button" class="btn btn-brand-outline btn-sm dropdown-toggle" data-bs-toggle="dropdown"><i class="bi bi-three-dots-vertical me-1"></i>Actions</button>
                  <ul class="dropdown-menu dropdown-menu-end">
                    <li><a class="dropdown-item" href="{% url 'khataapp:transaction_view' t.id %}"><i class="bi bi-eye me-1 text-primary"></i>View</a></li>
                    <li><a class="dropdown-item" href="{% url 'khataapp:transaction_edit' t.id %}"><i class="bi bi-pencil me-1 text-secondary"></i>Edit</a></li>
                    <li><hr class="dropdown-divider"></li>
                    <li>
                      <form method="post" action="{% url 'khataapp:transaction_delete' t.id %}" onsubmit="return confirm('Delete this cash entry?')" style="margin:0;">
                        {% csrf_token %}
                        <button type="submit" class="dropdown-item text-danger"><i class="bi bi-trash me-1"></i>Delete</button>
                      </form>
                    </li>
                  </ul>
                </div>""",
        """                <div class="action-icon-group">
                  <a href="{% url 'khataapp:transaction_view' t.id %}" class="btn btn-outline-primary btn-sm action-icon-btn" title="View Transaction" aria-label="View Transaction">
                    <i class="bi bi-eye"></i>
                  </a>
                  <a href="{% url 'khataapp:transaction_edit' t.id %}" class="btn btn-outline-secondary btn-sm action-icon-btn" title="Edit Transaction" aria-label="Edit Transaction">
                    <i class="bi bi-pencil"></i>
                  </a>
                  <form method="post" action="{% url 'khataapp:transaction_delete' t.id %}" onsubmit="return confirm('Delete this cash entry?')" style="display:inline;margin:0;">
                    {% csrf_token %}
                    <button type="submit" class="btn btn-outline-danger btn-sm action-icon-btn" title="Delete Cash Entry" aria-label="Delete Cash Entry">
                      <i class="bi bi-trash"></i>
                    </button>
                  </form>
                </div>"""
    ),
    'templates/reports/day_book.html': (
        """                <div class="dropdown">
                  <button type="button" class="btn btn-brand-outline btn-sm dropdown-toggle" data-bs-toggle="dropdown"><i class="bi bi-three-dots-vertical me-1"></i>Actions</button>
                  <ul class="dropdown-menu dropdown-menu-end">
                    <li><a class="dropdown-item" href="{% url 'khataapp:transaction_view' t.id %}"><i class="bi bi-eye me-1"></i>View</a></li>
                    <li><a class="dropdown-item" href="{% url 'khataapp:transaction_edit' t.id %}"><i class="bi bi-pencil me-1"></i>Edit</a></li>
                    <li><hr class="dropdown-divider"></li>
                    <li>
                      <form method="post" action="{% url 'khataapp:transaction_delete' t.id %}" onsubmit="return confirm('Delete this transaction?')" style="margin:0;">
                        {% csrf_token %}
                        <button type="submit" class="dropdown-item text-danger"><i class="bi bi-trash me-1"></i>Delete</button>
                      </form>
                    </li>
                  </ul>
                </div>""",
        """                <div class="action-icon-group">
                  <a href="{% url 'khataapp:transaction_view' t.id %}" class="btn btn-outline-primary btn-sm action-icon-btn" title="View Transaction" aria-label="View Transaction">
                    <i class="bi bi-eye"></i>
                  </a>
                  <a href="{% url 'khataapp:transaction_edit' t.id %}" class="btn btn-outline-secondary btn-sm action-icon-btn" title="Edit Transaction" aria-label="Edit Transaction">
                    <i class="bi bi-pencil"></i>
                  </a>
                  <form method="post" action="{% url 'khataapp:transaction_delete' t.id %}" onsubmit="return confirm('Delete this transaction?')" style="display:inline;margin:0;">
                    {% csrf_token %}
                    <button type="submit" class="btn btn-outline-danger btn-sm action-icon-btn" title="Delete Transaction" aria-label="Delete Transaction">
                      <i class="bi bi-trash"></i>
                    </button>
                  </form>
                </div>"""
    ),
    'templates/reports/purchase_report.html': (
        """                <div class="dropdown">
                  <button type="button" class="btn btn-brand-outline btn-sm dropdown-toggle" data-bs-toggle="dropdown"><i class="bi bi-three-dots-vertical me-1"></i>Actions</button>
                  <ul class="dropdown-menu dropdown-menu-end">
                    <li><a class="dropdown-item" href="{% url 'khataapp:transaction_view' purchase.id %}"><i class="bi bi-eye me-1 text-primary"></i>View</a></li>
                    <li><a class="dropdown-item" href="{% url 'khataapp:transaction_edit' purchase.id %}"><i class="bi bi-pencil me-1 text-secondary"></i>Edit</a></li>
                    <li><hr class="dropdown-divider"></li>
                    <li>
                      <form method="post" action="{% url 'khataapp:transaction_delete' purchase.id %}" onsubmit="return confirm('Delete this transaction?')" style="margin:0;">
                        {% csrf_token %}
                        <button type="submit" class="dropdown-item text-danger"><i class="bi bi-trash me-1"></i>Delete</button>
                      </form>
                    </li>
                  </ul>
                </div>""",
        """                <div class="action-icon-group">
                  <a href="{% url 'khataapp:transaction_view' purchase.id %}" class="btn btn-outline-primary btn-sm action-icon-btn" title="View Purchase" aria-label="View Purchase">
                    <i class="bi bi-eye"></i>
                  </a>
                  <a href="{% url 'khataapp:transaction_edit' purchase.id %}" class="btn btn-outline-secondary btn-sm action-icon-btn" title="Edit Purchase" aria-label="Edit Purchase">
                    <i class="bi bi-pencil"></i>
                  </a>
                  <form method="post" action="{% url 'khataapp:transaction_delete' purchase.id %}" onsubmit="return confirm('Delete this transaction?')" style="display:inline;margin:0;">
                    {% csrf_token %}
                    <button type="submit" class="btn btn-outline-danger btn-sm action-icon-btn" title="Delete Purchase" aria-label="Delete Purchase">
                      <i class="bi bi-trash"></i>
                    </button>
                  </form>
                </div>"""
    ),
    'templates/reports/sales_report.html': (
        """                <div class="dropdown">
                  <button type="button" class="btn btn-brand-outline btn-sm dropdown-toggle" data-bs-toggle="dropdown"><i class="bi bi-three-dots-vertical me-1"></i>Actions</button>
                  <ul class="dropdown-menu dropdown-menu-end">
                    <li><a class="dropdown-item" href="{% url 'khataapp:transaction_view' sale.id %}"><i class="bi bi-eye me-1 text-primary"></i>View</a></li>
                    <li><a class="dropdown-item" href="{% url 'khataapp:transaction_edit' sale.id %}"><i class="bi bi-pencil me-1 text-secondary"></i>Edit</a></li>
                    <li><hr class="dropdown-divider"></li>
                    <li>
                      <form method="post" action="{% url 'khataapp:transaction_delete' sale.id %}" onsubmit="return confirm('Delete this transaction?')" style="margin:0;">
                        {% csrf_token %}
                        <button type="submit" class="dropdown-item text-danger"><i class="bi bi-trash me-1"></i>Delete</button>
                      </form>
                    </li>
                  </ul>
                </div>""",
        """                <div class="action-icon-group">
                  <a href="{% url 'khataapp:transaction_view' sale.id %}" class="btn btn-outline-primary btn-sm action-icon-btn" title="View Sale" aria-label="View Sale">
                    <i class="bi bi-eye"></i>
                  </a>
                  <a href="{% url 'khataapp:transaction_edit' sale.id %}" class="btn btn-outline-secondary btn-sm action-icon-btn" title="Edit Sale" aria-label="Edit Sale">
                    <i class="bi bi-pencil"></i>
                  </a>
                  <form method="post" action="{% url 'khataapp:transaction_delete' sale.id %}" onsubmit="return confirm('Delete this transaction?')" style="display:inline;margin:0;">
                    {% csrf_token %}
                    <button type="submit" class="btn btn-outline-danger btn-sm action-icon-btn" title="Delete Sale" aria-label="Delete Sale">
                      <i class="bi bi-trash"></i>
                    </button>
                  </form>
                </div>"""
    ),
    'templates/reports/stock_summary.html': (
        """                <div class="dropdown">
                  <button type="button" class="btn btn-brand-outline btn-sm dropdown-toggle" data-bs-toggle="dropdown"><i class="bi bi-three-dots-vertical me-1"></i>Actions</button>
                  <ul class="dropdown-menu dropdown-menu-end">
                    <li><a class="dropdown-item" href="{% url 'commerce:product_detail' p.id %}"><i class="bi bi-eye me-1"></i>View Product</a></li>
                    <li><a class="dropdown-item" href="{% url 'commerce:product_edit' p.id %}"><i class="bi bi-pencil me-1"></i>Edit Product</a></li>
                    <li><a class="dropdown-item" href="{% url 'reports:inventory_books' %}?product_id={{ p.id }}"><i class="bi bi-journal-text me-1"></i>Stock Book</a></li>
                    <li><hr class="dropdown-divider"></li>
                    <li>
                      <form method="post" action="{% url 'commerce:product_delete' p.id %}" onsubmit="return confirm('Delete this product?')" style="margin:0;">
                        {% csrf_token %}
                        <button type="submit" class="dropdown-item text-danger"><i class="bi bi-trash me-1"></i>Delete</button>
                      </form>
                    </li>
                  </ul>
                </div>""",
        """                <div class="action-icon-group">
                  <a href="{% url 'commerce:product_detail' p.id %}" class="btn btn-outline-primary btn-sm action-icon-btn" title="View Product" aria-label="View Product">
                    <i class="bi bi-eye"></i>
                  </a>
                  <a href="{% url 'commerce:product_edit' p.id %}" class="btn btn-outline-secondary btn-sm action-icon-btn" title="Edit Product" aria-label="Edit Product">
                    <i class="bi bi-pencil"></i>
                  </a>
                  <a href="{% url 'reports:inventory_books' %}?product_id={{ p.id }}" class="btn btn-outline-info btn-sm action-icon-btn" title="Stock Book" aria-label="Stock Book">
                    <i class="bi bi-journal-text"></i>
                  </a>
                  <form method="post" action="{% url 'commerce:product_delete' p.id %}" onsubmit="return confirm('Delete this product?')" style="display:inline;margin:0;">
                    {% csrf_token %}
                    <button type="submit" class="btn btn-outline-danger btn-sm action-icon-btn" title="Delete Product" aria-label="Delete Product">
                      <i class="bi bi-trash"></i>
                    </button>
                  </form>
                </div>"""
    ),
    'templates/reports/voucher_report.html': (
        """                <div class="dropdown">
                  <button type="button" class="btn btn-brand-outline btn-sm dropdown-toggle" data-bs-toggle="dropdown"><i class="bi bi-three-dots-vertical me-1"></i>Actions</button>
                  <ul class="dropdown-menu dropdown-menu-end">
                    <li><a class="dropdown-item" href="{% url 'khataapp:transaction_view' v.id %}"><i class="bi bi-eye me-1"></i>View</a></li>
                    <li><a class="dropdown-item" href="{% url 'khataapp:transaction_edit' v.id %}"><i class="bi bi-pencil me-1"></i>Edit</a></li>
                    <li><hr class="dropdown-divider"></li>
                    <li>
                      <form method="post" action="{% url 'khataapp:transaction_delete' v.id %}" onsubmit="return confirm('Delete this voucher?')" style="margin:0;">
                        {% csrf_token %}
                        <button type="submit" class="dropdown-item text-danger"><i class="bi bi-trash me-1"></i>Delete</button>
                      </form>
                    </li>
                  </ul>
                </div>""",
        """                <div class="action-icon-group">
                  <a href="{% url 'khataapp:transaction_view' v.id %}" class="btn btn-outline-primary btn-sm action-icon-btn" title="View Voucher" aria-label="View Voucher">
                    <i class="bi bi-eye"></i>
                  </a>
                  <a href="{% url 'khataapp:transaction_edit' v.id %}" class="btn btn-outline-secondary btn-sm action-icon-btn" title="Edit Voucher" aria-label="Edit Voucher">
                    <i class="bi bi-pencil"></i>
                  </a>
                  <form method="post" action="{% url 'khataapp:transaction_delete' v.id %}" onsubmit="return confirm('Delete this voucher?')" style="display:inline;margin:0;">
                    {% csrf_token %}
                    <button type="submit" class="btn btn-outline-danger btn-sm action-icon-btn" title="Delete Voucher" aria-label="Delete Voucher">
                      <i class="bi bi-trash"></i>
                    </button>
                  </form>
                </div>"""
    ),
    'templates/reports/outstanding.html': (
        """                <div class="btn-group btn-group-sm">
                  <a href="{% url 'reports:party_ledger' %}?party={{ p.id }}" class="btn btn-brand-outline" title="View Detailed Ledger">
                    <i class="bi bi-journal-text me-1"></i>Ledger
                  </a>
                  <a href="{% url 'khataapp:party_view' p.id %}" class="btn btn-brand-outline" title="Party 360 View">
                    <i class="bi bi-person"></i>
                  </a>
                </div>""",
        """                <div class="action-icon-group">
                  <a href="{% url 'reports:party_ledger' %}?party={{ p.id }}" class="btn btn-outline-info btn-sm action-icon-btn" title="View Detailed Ledger" aria-label="View Detailed Ledger">
                    <i class="bi bi-journal-text"></i>
                  </a>
                  <a href="{% url 'khataapp:party_view' p.id %}" class="btn btn-outline-primary btn-sm action-icon-btn" title="Party 360 View" aria-label="Party 360 View">
                    <i class="bi bi-person"></i>
                  </a>
                </div>"""
    ),
    'templates/reports/party_ledger.html': (
        """                {% if item.action_url %}
                  <a href="{{ item.action_url }}" class="btn btn-sm btn-brand-outline" title="View details">
                    <i class="bi bi-eye"></i>
                  </a>
                {% else %}
                  <button type="button" class="btn btn-sm btn-light disabled" title="No details available">
                    <i class="bi bi-eye text-muted"></i>
                  </button>
                {% endif %}""",
        """                <div class="action-icon-group">
                  {% if item.action_url %}
                    <a href="{{ item.action_url }}" class="btn btn-outline-primary btn-sm action-icon-btn" title="View details" aria-label="View details">
                      <i class="bi bi-eye"></i>
                    </a>
                  {% else %}
                    <button type="button" class="btn btn-outline-secondary btn-sm action-icon-btn disabled" title="No details available" aria-label="No details available">
                      <i class="bi bi-eye text-muted"></i>
                    </button>
                  {% endif %}
                </div>"""
    ),
    'templates/reports/quotation_report.html': (
        """                <a class="btn btn-brand-outline btn-sm" href="{% url 'commerce:quotation_detail' q.id %}">
                  <i class="bi bi-eye me-1"></i>View
                </a>""",
        """                <div class="action-icon-group">
                  <a class="btn btn-outline-primary btn-sm action-icon-btn" href="{% url 'commerce:quotation_detail' q.id %}" title="View Quotation" aria-label="View Quotation">
                    <i class="bi bi-eye"></i>
                  </a>
                </div>"""
    ),
    'templates/reports/checklist_list.html': (
        """                <a href="{% url 'reports:checklist_detail' c.id %}" class="btn btn-sm btn-brand-outline">
                    <i class="bi bi-card-checklist me-1"></i>Tasks
                  </a>""",
        """                <div class="action-icon-group">
                  <a href="{% url 'reports:checklist_detail' c.id %}" class="btn btn-outline-primary btn-sm action-icon-btn" title="View Tasks" aria-label="View Tasks">
                    <i class="bi bi-card-checklist"></i>
                  </a>
                </div>"""
    ),
    'templates/reports/query_list.html': (
        """                <a class="btn btn-outline-secondary btn-sm" href="{% url 'reports:query_detail' t.id %}">
                    <i class="bi bi-box-arrow-up-right me-1"></i>Open
                  </a>""",
        """                <div class="action-icon-group">
                  <a class="btn btn-outline-primary btn-sm action-icon-btn" href="{% url 'reports:query_detail' t.id %}" title="Open Query" aria-label="Open Query">
                    <i class="bi bi-box-arrow-up-right"></i>
                  </a>
                </div>"""
    )
}

for path, (target, repl) in replacements.items():
    if not os.path.exists(path):
        print(f"NOT FOUND: {path}")
        continue
    with open(path, 'r', encoding='utf-8') as f:
        content = f.read()
    content_norm = content.replace('\r\n', '\n')
    target_norm = target.replace('\r\n', '\n')
    if target_norm in content_norm:
        content_norm = content_norm.replace(target_norm, repl)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content_norm)
        print(f"SUCCESS: {path}")
    else:
        print(f"TARGET NOT FOUND IN: {path}")

