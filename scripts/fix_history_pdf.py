path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\billing\templates\billing\history.html"
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

# Replace missing invoice-pdf route with clean span or valid link if invoice model has receipt
text = text.replace(
    """                <td class="fw-bold text-dark font-monospace">
                  <a href="{% url 'billing:invoice-pdf' inv.id %}" target="_blank" class="text-decoration-none">
                    <i class="bi bi-file-earmark-pdf text-danger me-1"></i>{{ inv.invoice_number }}
                  </a>
                </td>""",
    """                <td class="fw-bold text-dark font-monospace">
                  <span class="badge bg-light text-dark border">
                    <i class="bi bi-file-earmark-text text-primary me-1"></i>{{ inv.invoice_number }}
                  </span>
                </td>"""
)

text = text.replace(
    """                <td class="text-end">
                  <a href="{% url 'billing:invoice-pdf' inv.id %}" class="btn btn-sm btn-brand-outline" target="_blank" title="Download PDF Receipt" aria-label="Download PDF Receipt">
                    <i class="bi bi-download me-1"></i>PDF
                  </a>
                </td>""",
    """                <td class="text-end">
                  {% if inv.receipt_url %}
                    <a href="{{ inv.receipt_url }}" class="btn btn-sm btn-brand-outline" target="_blank" title="Download Receipt" aria-label="Download Receipt">
                      <i class="bi bi-download me-1"></i>Receipt
                    </a>
                  {% else %}
                    <span class="text-muted small">Generated</span>
                  {% endif %}
                </td>"""
)

with open(path, "w", encoding="utf-8") as f:
    f.write(text)

print("Updated history.html invoice-pdf reference")

