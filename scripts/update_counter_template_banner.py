import os

template_path = os.path.join(os.path.dirname(__file__), "..", "templates", "pos", "counters_list.html")

with open(template_path, "r", encoding="utf-8") as f:
    text = f.read()

target = """    <div class="d-flex flex-wrap justify-content-between align-items-center mb-4 pb-3 border-bottom">
        <div>
            <h2 class="h3 fw-bold text-gray-800 mb-1">
                <i class="bi bi-display text-primary me-2"></i>Billing Counters & Terminals
            </h2>
            <p class="text-muted mb-0">Configure multi-counter retail setups, staff assignments, and warehouse dispatches</p>
        </div>
        <div class="d-flex gap-2">
            <a href="{% url 'pos:dashboard' %}" class="btn btn-outline-secondary">
                <i class="bi bi-speedometer2 me-1"></i>POS Dashboard
            </a>
            <button class="btn btn-primary fw-bold" data-bs-toggle="modal" data-bs-target="#createCounterModal">
                <i class="bi bi-plus-circle me-1"></i>Add Billing Counter
            </button>
        </div>
    </div>"""

replacement = """    <div class="d-flex flex-wrap justify-content-between align-items-center mb-4 pb-3 border-bottom">
        <div>
            <h2 class="h3 fw-bold text-gray-800 mb-1">
                <i class="bi bi-display text-primary me-2"></i>Billing Counters & Terminals
            </h2>
            <p class="text-muted mb-0">Configure multi-counter retail setups, staff assignments, and warehouse dispatches</p>
        </div>
        <div class="d-flex align-items-center gap-2">
            <div class="badge bg-light text-dark border p-2 me-2">
                <i class="bi bi-shield-check text-primary me-1"></i>Active Counters: 
                <strong>{{ active_counters_count }}</strong> / 
                <strong>{% if max_counters >= 999 %}Unlimited{% else %}{{ max_counters }}{% endif %}</strong>
            </div>
            <a href="{% url 'pos:dashboard' %}" class="btn btn-outline-secondary">
                <i class="bi bi-speedometer2 me-1"></i>POS Dashboard
            </a>
            {% if can_create_counter %}
            <button class="btn btn-primary fw-bold" data-bs-toggle="modal" data-bs-target="#createCounterModal">
                <i class="bi bi-plus-circle me-1"></i>Add Billing Counter
            </button>
            {% else %}
            <button class="btn btn-secondary fw-bold" disabled title="Plan limit reached. Upgrade to add more counters.">
                <i class="bi bi-lock me-1"></i>Plan Limit Reached
            </button>
            {% endif %}
        </div>
    </div>"""

assert target in text, "Target header not found in counters_list.html"
text = text.replace(target, replacement, 1)

with open(template_path, "w", encoding="utf-8") as f:
    f.write(text)

print("Updated counters_list.html with entitlement banner!")

