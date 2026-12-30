p = r'C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\templates\core_settings\settings_dashboard.html'
with open(p, 'r', encoding='utf-8') as f:
    c = f.read()

target = """{% block content %}
<div class="settings-center">
  <div class="settings-header">
    <div>
      <h1>Unified Settings Center</h1>
      <p>All billing and accounting settings in one place.</p>
    </div>
    <div class="settings-actions">
      <input id="settings-search" type="text" placeholder="Search settings..." aria-label="Search settings">
    </div>
  </div>"""

replacement = """{% block content %}
<div class="container-fluid py-3 ds-page">
  <!-- Top Toolbar -->
  <div class="ds-card mb-3">
    <div class="ds-card-body">
      <div class="ds-toolbar">
        <div class="ds-toolbar-title">
          <nav aria-label="breadcrumb">
            <ol class="breadcrumb mb-1" style="font-size: 0.8rem;">
              <li class="breadcrumb-item"><a href="{% url 'accounts:dashboard' %}" class="text-decoration-none">Dashboard</a></li>
              <li class="breadcrumb-item"><a href="{% url 'core_settings:dashboard' %}" class="text-decoration-none">Settings</a></li>
              <li class="breadcrumb-item active" aria-current="page">Settings Center</li>
            </ol>
          </nav>
          <h2 class="mb-0 fw-bold">Unified Settings Center</h2>
          <p class="text-muted mb-0">System preferences, integration connections, tax rules, and operational configs.</p>
        </div>
        <div class="ds-toolbar-actions">
          <div class="input-group input-group-sm" style="min-width: 240px;">
            <span class="input-group-text bg-white border-end-0"><i class="bi bi-search text-muted"></i></span>
            <input id="settings-search" type="text" class="form-control border-start-0" placeholder="Search settings..." aria-label="Search settings">
          </div>
          <a href="{% url 'core_settings:dashboard' %}" class="btn btn-outline-secondary btn-sm">
            <i class="bi bi-gear me-1"></i> Core Settings
          </a>
          <a href="{% url 'billing:plan_management' %}" class="btn btn-outline-secondary btn-sm">
            <i class="bi bi-credit-card me-1"></i> Plans
          </a>
        </div>
      </div>
    </div>
  </div>

  <!-- Connected Services & Health Metric Grid -->
  <div class="ds-metric-grid mb-3">
    <div class="ds-card ds-metric-card">
      <div class="ds-card-body">
        <div class="d-flex align-items-center justify-content-between mb-1">
          <span class="text-muted small text-uppercase fw-bold">Company Profile</span>
          {% if status_cards.company_config_status == 'Configured' %}
            <span class="badge bg-success-subtle text-success border border-success-subtle">Configured</span>
          {% else %}
            <span class="badge bg-warning-subtle text-warning border border-warning-subtle">Needs Setup</span>
          {% endif %}
        </div>
        <div class="fs-4 fw-bold text-dark">{{ status_cards.company_config_status }}</div>
        <div class="small text-muted mt-1">Identity &amp; GSTIN records</div>
      </div>
    </div>

    <div class="ds-card ds-metric-card">
      <div class="ds-card-body">
        <div class="d-flex align-items-center justify-content-between mb-1">
          <span class="text-muted small text-uppercase fw-bold">Tax &amp; Slabs</span>
          {% if status_cards.tax_setup_status == 'Configured' %}
            <span class="badge bg-success-subtle text-success border border-success-subtle">Configured</span>
          {% else %}
            <span class="badge bg-secondary-subtle text-secondary border border-secondary-subtle">Default Rates</span>
          {% endif %}
        </div>
        <div class="fs-4 fw-bold text-dark">{{ status_cards.tax_setup_status }}</div>
        <div class="small text-muted mt-1">GST &amp; invoice tax rules</div>
      </div>
    </div>

    <div class="ds-card ds-metric-card">
      <div class="ds-card-body">
        <div class="d-flex align-items-center justify-content-between mb-1">
          <span class="text-muted small text-uppercase fw-bold">Printer Engine</span>
          {% if status_cards.printer_ready_status == 'Ready' %}
            <span class="badge bg-success-subtle text-success border border-success-subtle">Ready</span>
          {% else %}
            <span class="badge bg-danger-subtle text-danger border border-danger-subtle">Not Ready</span>
          {% endif %}
        </div>
        <div class="fs-4 fw-bold text-dark">{{ status_cards.printer_ready_status }}</div>
        <div class="small text-muted mt-1">Thermal &amp; A4 document engine</div>
      </div>
    </div>

    <div class="ds-card ds-metric-card">
      <div class="ds-card-body">
        <div class="d-flex align-items-center justify-content-between mb-1">
          <span class="text-muted small text-uppercase fw-bold">WhatsApp Service</span>
          {% if status_cards.whatsapp_connected_status == 'Connected' %}
            <span class="badge bg-success-subtle text-success border border-success-subtle">Connected</span>
          {% else %}
            <span class="badge bg-secondary-subtle text-secondary border border-secondary-subtle">Not Connected</span>
          {% endif %}
        </div>
        <div class="fs-4 fw-bold text-dark">{{ status_cards.whatsapp_connected_status }}</div>
        <div class="small text-muted mt-1">Messaging &amp; alert channel</div>
      </div>
    </div>
  </div>

<div class="settings-center">"""

assert target in c, "Target not found in settings_dashboard.html"
c2 = c.replace(target, replacement, 1)

# Also close the outer container-fluid ds-page at the end of block content
idx_end = c2.rfind('{% endblock %}')
assert idx_end != -1
c3 = c2[:idx_end] + "</div>\n" + c2[idx_end:]

with open(p, 'w', encoding='utf-8') as f:
    f.write(c3)

print("SUCCESS: Standardized settings_dashboard.html with CRM tokens & live Connected Services grid")

