with open('billing/templates/billing/user_form.html', 'rb') as f:
    content = f.read().decode('utf-8')

# Target block
old_block = """  <div class="d-flex justify-content-between align-items-center flex-wrap gap-2">
    <div>
      <h3 class="mb-0">{% if mode == "edit" %}User Management{% else %}Add Linked User{% endif %}</h3>
      <div class="text-muted small">
        {% if mode == "edit" %}
          One place to manage login, portals, permissions, features, and activity.
        {% else %}
          Create a new user linked to your billing profile.
        {% endif %}
      </div>
    </div>
    <div class="d-flex gap-2">
      <a class="btn btn-outline-secondary btn-sm" href="{% url 'billing:users_manage' %}">Back</a>
      <a class="btn btn-outline-secondary btn-sm" href="{% url 'accounts:edit_profile' %}">Profile</a>
    </div>
  </div>

  <hr>"""

new_block = """  <div class="ds-card mb-3">
    <div class="ds-card-body p-3">
      <div class="ds-toolbar d-flex justify-content-between align-items-center flex-wrap gap-2">
        <div class="ds-toolbar-title">
          <nav aria-label="breadcrumb">
            <ol class="breadcrumb mb-1" style="font-size: 0.8rem;">
              <li class="breadcrumb-item"><a href="{% url 'accounts:dashboard' %}" class="text-decoration-none">Dashboard</a></li>
              <li class="breadcrumb-item"><a href="{% url 'billing:dashboard' %}" class="text-decoration-none">Billing</a></li>
              <li class="breadcrumb-item"><a href="{% url 'billing:users_manage' %}" class="text-decoration-none">Users</a></li>
              <li class="breadcrumb-item active" aria-current="page">{% if mode == "edit" %}Edit User #{{ member.id }}{% else %}Add User{% endif %}</li>
            </ol>
          </nav>
          <h3 class="mb-0 fw-bold">{% if mode == "edit" %}Billing User Management — {{ member.email }}{% else %}Add Linked User{% endif %}</h3>
          <div class="text-muted small">
            {% if mode == "edit" %}
              Enterprise-grade profile, role assignment, multi-module RBAC permissions, ABAC policy engine, and audit activity.
            {% else %}
              Create a new user linked to your billing profile.
            {% endif %}
          </div>
        </div>
        <div class="ds-toolbar-actions d-flex gap-2">
          <a class="btn btn-brand-outline btn-sm" href="{% url 'billing:users_manage' %}">
            <i class="bi bi-arrow-left me-1"></i> <span>Back to Users</span>
          </a>
          <a class="btn btn-brand-outline btn-sm" href="{% url 'accounts:edit_profile' %}">
            <i class="bi bi-person me-1"></i> <span>My Profile</span>
          </a>
        </div>
      </div>
    </div>
  </div>"""

content_normalized = content.replace('\r\n', '\n')
if old_block in content_normalized:
    content_normalized = content_normalized.replace(old_block, new_block)
    with open('billing/templates/billing/user_form.html', 'wb') as f:
        f.write(content_normalized.encode('utf-8'))
    print("SUCCESS: user_form.html header modernized to CRM standard.")
else:
    print("ERROR: old_block not found in content_normalized")

