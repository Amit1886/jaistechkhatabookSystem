path = 'crm/templates/crm/customers_list.html'
with open(path, 'r', encoding='utf-8') as f:
    c = f.read().replace('\r\n', '\n')

import re
pattern = r'<div class="d-flex gap-1 justify-content-end align-items-center">(\s*{% if customer\.user\.mobile %}.*?)(<a href="{% url \'crm:customer_edit\' customer\.pk %}" class="btn btn-outline-secondary btn-sm p-1".*?)\s*(<a href="{% url \'crm:customer_360\' customer\.pk %}" class="btn btn-purple btn-sm py-1 px-2".*?</div>)'

# Let's inspect the exact block
old_block = """                <div class="d-flex gap-1 justify-content-end align-items-center">
                  {% if customer.user.mobile %}
                    <a href="https://wa.me/{{ customer.user.mobile|cut:' ' }}" target="_blank" rel="noopener" class="btn btn-outline-success btn-sm p-1" title="WhatsApp"><i class="bi bi-whatsapp" style="font-size:12px;"></i></a>
                    <a href="tel:{{ customer.user.mobile }}" class="btn btn-outline-primary btn-sm p-1" title="Call"><i class="bi bi-telephone" style="font-size:12px;"></i></a>
                  {% endif %}
                  {% if customer.user.email %}
                    <a href="mailto:{{ customer.user.email }}" class="btn btn-outline-secondary btn-sm p-1" title="Email"><i class="bi bi-envelope" style="font-size:12px;"></i></a>
                  {% endif %}
                  <a href="{% url 'crm:customer_edit' customer.pk %}" class="btn btn-outline-secondary btn-sm p-1" title="Edit customer" aria-label="Edit customer {{ customer.user.get_full_name|default:customer.user.username }}"><i class="bi bi-pencil" style="font-size:12px;"></i></a>
                  <a href="{% url 'crm:customer_360' customer.pk %}" class="btn btn-purple btn-sm py-1 px-2" style="font-size:11px;" title="Open CRM 360°"><i class="bi bi-speedometer2 me-1"></i>360°</a>
                </div>"""

# Standardized:
new_block = """                <div class="action-icon-group">
                  {% if customer.user.mobile %}
                    <a href="https://wa.me/{{ customer.user.mobile|cut:' ' }}" target="_blank" rel="noopener" class="btn btn-outline-success btn-sm action-icon-btn" title="WhatsApp" aria-label="WhatsApp"><i class="bi bi-whatsapp"></i></a>
                    <a href="tel:{{ customer.user.mobile }}" class="btn btn-outline-primary btn-sm action-icon-btn" title="Call" aria-label="Call"><i class="bi bi-telephone"></i></a>
                  {% endif %}
                  {% if customer.user.email %}
                    <a href="mailto:{{ customer.user.email }}" class="btn btn-outline-secondary btn-sm action-icon-btn" title="Email" aria-label="Email"><i class="bi bi-envelope"></i></a>
                  {% endif %}
                  <a href="{% url 'crm:customer_edit' customer.pk %}" class="btn btn-outline-secondary btn-sm action-icon-btn" title="Edit Customer" aria-label="Edit Customer"><i class="bi bi-pencil"></i></a>
                  <a href="{% url 'crm:customer_360' customer.pk %}" class="btn btn-outline-primary btn-sm action-icon-btn" title="Open CRM 360°" aria-label="Open CRM 360°"><i class="bi bi-speedometer2"></i></a>
                </div>"""

# Try direct substring or regex
if "cust-expand-icon" in c:
    # Use regex
    reg = re.compile(r'<div class="d-flex gap-1 justify-content-end align-items-center">[\s\S]*?<a href="{% url \'crm:customer_360\' customer\.pk %}"[\s\S]*?</div>', re.MULTILINE)
    match = reg.search(c)
    if match:
        c = c[:match.start()] + new_block + c[match.end():]
        with open(path, 'w', encoding='utf-8') as f:
            f.write(c)
        print("SUCCESS: customers_list.html updated")
    else:
        print("REGEX NO MATCH in customers_list.html")

