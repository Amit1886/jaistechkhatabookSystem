import re

path = "crm/templates/crm/deals_list.html"
with open(path, "r", encoding="utf-8") as f:
    content = f.read()

# 1. Update counter in header
content = re.sub(
    r'<p class="text-muted small mb-0">{{ deals\|length }} deal{{ deals\|length\|pluralize:"s" }} found</p>',
    r'<p class="text-muted small mb-0">{% if total_count is not None %}{{ total_count }}{% else %}{{ deals|length }}{% endif %} deal{% if total_count is not None %}{{ total_count|pluralize:"s" }}{% else %}{{ deals|length|pluralize:"s" }}{% endif %} found</p>',
    content
)

# 2. Add pagination controls
pagination_html = """          {% endfor %}
            </tbody>
          </table>
        </div>

        {% if is_paginated and page_obj %}
        <div class="card-footer d-flex flex-wrap align-items-center justify-content-between p-3 border-top bg-white">
          <div class="small text-muted mb-2 mb-sm-0">
            Showing <strong>{{ page_obj.start_index }}</strong> to <strong>{{ page_obj.end_index }}</strong> of <strong>{{ paginator.count }}</strong> deals
          </div>
          <nav aria-label="Deal pagination">
            <ul class="pagination pagination-sm mb-0">
              <li class="page-item {% if not page_obj.has_previous %}disabled{% endif %}">
                <a class="page-link" href="?page=1{% if extra_query %}&{{ extra_query }}{% endif %}" aria-label="First">&laquo; First</a>
              </li>
              <li class="page-item {% if not page_obj.has_previous %}disabled{% endif %}">
                <a class="page-link" href="?page={% if page_obj.has_previous %}{{ page_obj.previous_page_number }}{% else %}1{% endif %}{% if extra_query %}&{{ extra_query }}{% endif %}" aria-label="Previous">Prev</a>
              </li>

              {% for num in paginator.page_range %}
                {% if num == page_obj.number %}
                  <li class="page-item active" aria-current="page">
                    <span class="page-link bg-purple border-purple text-white">{{ num }}</span>
                  </li>
                {% elif num > page_obj.number|add:'-3' and num < page_obj.number|add:'3' %}
                  <li class="page-item">
                    <a class="page-link" href="?page={{ num }}{% if extra_query %}&{{ extra_query }}{% endif %}">{{ num }}</a>
                  </li>
                {% elif num == 1 or num == paginator.num_pages %}
                  <li class="page-item">
                    <a class="page-link" href="?page={{ num }}{% if extra_query %}&{{ extra_query }}{% endif %}">{{ num }}</a>
                  </li>
                {% elif num == page_obj.number|add:'-3' or num == page_obj.number|add:'3' %}
                  <li class="page-item disabled"><span class="page-link">…</span></li>
                {% endif %}
              {% endfor %}

              <li class="page-item {% if not page_obj.has_next %}disabled{% endif %}">
                <a class="page-link" href="?page={% if page_obj.has_next %}{{ page_obj.next_page_number }}{% else %}{{ paginator.num_pages }}{% endif %}{% if extra_query %}&{{ extra_query }}{% endif %}" aria-label="Next">Next</a>
              </li>
              <li class="page-item {% if not page_obj.has_next %}disabled{% endif %}">
                <a class="page-link" href="?page={{ paginator.num_pages }}{% if extra_query %}&{{ extra_query }}{% endif %}" aria-label="Last">Last &raquo;</a>
              </li>
            </ul>
          </nav>
        </div>
        {% endif %}"""

target = """          {% endfor %}
            </tbody>
          </table>
        </div>"""

if target in content:
    content = content.replace(target, pagination_html, 1)
    print("Replaced pagination target successfully")
else:
    # try normalized CRLF/LF
    content = re.sub(
        r'\{\%\s*endfor\s*\%\}\s*</tbody>\s*</table>\s*</div>',
        pagination_html,
        content
    )
    print("Replaced via regex pattern")

with open(path, "w", encoding="utf-8") as f:
    f.write(content)

print("Updated deals_list.html successfully")

