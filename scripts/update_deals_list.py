path = 'crm/templates/crm/deals_list.html'
with open(path, 'r', encoding='utf-8') as f:
    c = f.read().replace('\r\n', '\n')

import re
pattern = r'<div class="d-flex gap-1 justify-content-end align-items-center">\s*<a href="{% url \'crm:customer_360\' deal\.customer\.pk %}#deals" class="btn btn-outline-primary btn-sm p-1" title="View Customer [^"]*">\s*<i class="bi bi-speedometer2"[^>]*></i>\s*</a>\s*</div>'

replacement = '''<div class="action-icon-group">
                    <a href="{% url 'crm:customer_360' deal.customer.pk %}#deals" class="btn btn-outline-primary btn-sm action-icon-btn" title="View Customer 360°" aria-label="View Customer 360°">
                      <i class="bi bi-speedometer2"></i>
                    </a>
                  </div>'''

new_c = re.sub(pattern, replacement, c)
if new_c != c:
    with open(path, 'w', encoding='utf-8') as f:
        f.write(new_c)
    print("SUCCESS: deals_list.html updated")
else:
    print("NO MATCH in deals_list.html")

