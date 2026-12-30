# PHASE 13C — Language Selector Integration Report

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Django:** 5.2.5  
**Increment:** 13C-9  
**Status:** COMPLETE (8 / 8 Portals Integrated)

---

## 1. Overview & Architecture

To achieve unified language selection across all ERP portals without duplicating headers or sidebars, a centralized language selector component was authored at:
`templates/core/_language_selector.html`

### Implementation Detail
```django
{% load i18n %}
<form action="{% url 'set_language' %}" method="post" class="d-inline-flex align-items-center me-2 lang-selector-form">
    {% csrf_token %}
    <input name="next" type="hidden" value="{{ request.get_full_path|default:'/' }}">
    <div class="input-group input-group-sm">
        <span class="input-group-text bg-white border-end-0 py-0 px-2" style="font-size:12px; color:#4f46e5;">
            <i class="bi bi-translate"></i>
        </span>
        <select name="language" onchange="this.form.submit()" class="form-select form-select-sm border-start-0 py-1 ps-1 pe-4 fw-semibold text-dark shadow-none" style="font-size:12px; border-radius: 0 6px 6px 0; cursor:pointer;" aria-label="Select Language">
            <option value="en" {% if LANGUAGE_CODE == 'en' or LANGUAGE_CODE == 'en-us' or not LANGUAGE_CODE %}selected{% endif %}>English</option>
            <option value="hi" {% if LANGUAGE_CODE == 'hi' %}selected{% endif %}>हिन्दी</option>
        </select>
    </div>
</form>
```

---

## 2. Shell Integration Matrix

| Portal Shell | Path | Selector Mechanism | Verification Status |
| :--- | :--- | :--- | :--- |
| **Core ERP Shell** | `templates/core/base_ui.html` | Topbar Right (`{% include "core/_language_selector.html" %}`) | PASS (HTTP 200) |
| **Universal Screen** | `templates/core/pc_universal.html` | Inherited from `base_ui.html` | PASS (HTTP 200) |
| **Customer/Supplier Portal** | `portal/templates/portal/base_portal.html` | Topbar Navigation (`{% include "core/_language_selector.html" %}`) | PASS (HTTP 200) |
| **Vendor Storefront Admin** | `storefront/templates/storefront/vendor_admin_shell.html` | Topbar Controls (`{% include "core/_language_selector.html" %}`) | PASS (HTTP 200) |
| **Enterprise Control Center** | `enterprise_control_center/templates/enterprise_control_center/admin/base.html` | Header Actions (`{% include "core/_language_selector.html" %}`) | PASS (HTTP 200) |
| **Content Studio** | `content_studio/templates/content_studio/base.html` | Inherited from `base_ui.html` | PASS (HTTP 200) |
| **Superadmin (Jazzmin)** | `khatapro/settings.py` + `templates/admin/base_site.html` | Topbar dropdown via `language_chooser: True` | PASS (HTTP 200) |
| **Permissions Page** | `templates/core_settings/user_permissions.html` | Inherited from `base.html` -> `base_ui.html` | PASS (HTTP 200) |

---

## 3. Session & Persistence Verification
- **Target Route:** `POST /i18n/setlang/`
- **CSRF Token:** Handled securely via `{% csrf_token %}`.
- **Redirects:** Safely preserves `request.get_full_path` in `next` input.
- **Cookie Synchronization:** Sets `django_language=hi` / `django_language=en` with proper session persistence.
- **Tenant & Authentication:** User remains authenticated with tenant context preserved across all portals.

