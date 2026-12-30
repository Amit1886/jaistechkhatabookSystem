path = 'templates/company/payment_gateways/list.html'
with open(path, 'r', encoding='utf-8') as f:
    c = f.read().replace('\r\n', '\n')

old_block = """          <div class="d-flex gap-2">
            {% if p.is_connected %}
            <form method="POST"
              action="{% url 'company:payment_gateway_test' p.provider %}{% if company %}?company_id={{ company.id }}{% endif %}"
              class="d-inline">
              {% csrf_token %}
              <button type="submit" class="btn btn-sm btn-outline-info" title="Test Connection">
                <i class="bi bi-activity"></i> Test
              </button>
            </form>
            <form method="POST"
              action="{% url 'company:payment_gateway_disconnect' p.provider %}{% if company %}?company_id={{ company.id }}{% endif %}"
              class="d-inline" onsubmit="return confirm('Are you sure you want to disconnect {{ p.name }}?');">
              {% csrf_token %}
              <button type="submit" class="btn btn-sm btn-outline-danger">Disconnect</button>
            </form>
            {% endif %}
          </div>"""

new_block = """          <div class="action-icon-group">
            {% if p.is_connected %}
            <form method="POST"
              action="{% url 'company:payment_gateway_test' p.provider %}{% if company %}?company_id={{ company.id }}{% endif %}"
              style="display:inline;margin:0;">
              {% csrf_token %}
              <button type="submit" class="btn btn-outline-info btn-sm action-icon-btn" title="Test Connection" aria-label="Test Connection">
                <i class="bi bi-activity"></i>
              </button>
            </form>
            <form method="POST"
              action="{% url 'company:payment_gateway_disconnect' p.provider %}{% if company %}?company_id={{ company.id }}{% endif %}"
              style="display:inline;margin:0;" onsubmit="return confirm('Are you sure you want to disconnect {{ p.name }}?');">
              {% csrf_token %}
              <button type="submit" class="btn btn-outline-danger btn-sm action-icon-btn" title="Disconnect {{ p.name }}" aria-label="Disconnect {{ p.name }}">
                <i class="bi bi-power"></i>
              </button>
            </form>
            {% endif %}
          </div>"""

if old_block in c:
    c = c.replace(old_block, new_block)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(c)
    print("SUCCESS: Updated payment gateways list")
else:
    print("OLD BLOCK NOT FOUND")
