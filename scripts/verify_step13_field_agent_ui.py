import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'

import django
django.setup()

from django.test import RequestFactory
from django.contrib.auth import get_user_model
from django.urls import reverse
from khataapp import views as khata_views
from khataapp.models import FieldAgent

User = get_user_model()

def test_step13_field_agent_ui():
    print("=== Step 13 Verification: Field Agent Management UI ===")
    factory = RequestFactory()

    # 1. Identify staff / admin user
    admin_user = User.objects.filter(is_superuser=True).first()
    if not admin_user:
        admin_user = User.objects.filter(is_staff=True).first()
    assert admin_user is not None, "Admin/Staff user required"
    print(f"[OK] Found admin user: {admin_user.username}")

    # 2. Test GET /app/agents/manage/ for authorized admin
    req_list = factory.get(reverse('khataapp:field_agent_list'))
    req_list.user = admin_user
    resp_list = khata_views.field_agent_list(req_list)
    assert resp_list.status_code == 200, f"Expected 200 on field_agent_list, got {resp_list.status_code}"
    content_list = resp_list.content.decode('utf-8')
    assert 'ds-page' in content_list, "Missing ds-page in agent_list"
    assert 'ds-card' in content_list, "Missing ds-card in agent_list"
    assert 'ds-toolbar' in content_list, "Missing ds-toolbar in agent_list"
    assert 'ds-table-wrap table-responsive' in content_list, "Missing ds-table-wrap in agent_list"
    assert 'table ds-table' in content_list, "Missing table ds-table in agent_list"
    print("[PASS] 1. GET /app/agents/manage/ returned 200 with CRM table & layout")

    # 3. Test GET /app/agents/manage/ for unprivileged user (renders agent_locked)
    normal_user = User.objects.filter(role='customer').first()
    if not normal_user:
        normal_user = User.objects.create_user(username='test_customer_agent_user', password='password123', role='customer')
    else:
        normal_user.role = 'customer'
        normal_user.is_staff = False
        normal_user.is_superuser = False
        normal_user.save()
    req_locked = factory.get(reverse('khataapp:field_agent_list'))
    req_locked.user = normal_user
    resp_locked = khata_views.field_agent_list(req_locked)
    assert resp_locked.status_code == 200, f"Expected 200 on locked view, got {resp_locked.status_code}"
    content_locked = resp_locked.content.decode('utf-8')
    assert 'Field Agents Locked' in content_locked, "Missing 'Field Agents Locked' in locked template"
    assert 'ds-card' in content_locked, "Missing ds-card in agent_locked"
    assert 'Upgrade Plan' in content_locked, "Missing 'Upgrade Plan' CTA in agent_locked"
    print("[PASS] 2. GET /app/agents/manage/ for non-admin rendered agent_locked with CRM styling & upgrade CTA")

    # 4. Test GET /app/agents/create/
    req_create = factory.get(reverse('khataapp:field_agent_create'))
    req_create.user = admin_user
    resp_create = khata_views.field_agent_create(req_create)
    assert resp_create.status_code == 200, f"Expected 200 on field_agent_create, got {resp_create.status_code}"
    content_create = resp_create.content.decode('utf-8')
    assert 'ds-page' in content_create, "Missing ds-page in agent_form"
    assert 'ds-card' in content_create, "Missing ds-card in agent_form"
    assert 'btn-brand' in content_create, "Missing btn-brand in agent_form"
    assert 'Identity & Role' in content_create, "Missing 'Identity & Role' section"
    assert 'Work Assignment' in content_create, "Missing 'Work Assignment' section"
    print("[PASS] 3. GET /app/agents/create/ returned 200 with CRM cards & form layout")

    # 5. Test GET /app/agents/<id>/edit/
    agent = FieldAgent.objects.filter(owner=admin_user).first()
    if not agent:
        # Create a test agent owned by admin_user
        agent_user = User.objects.filter(is_staff=False).exclude(id=normal_user.id).first()
        if not agent_user:
            agent_user = User.objects.create_user(username='test_field_agent_obj', password='password123')
        agent = FieldAgent.objects.create(
            owner=admin_user,
            user=agent_user,
            role='collector',
            is_active=True
        )
    print(f"[OK] Using field agent id={agent.id} (owner={agent.owner.username})")

    req_edit = factory.get(reverse('khataapp:field_agent_edit', args=[agent.id]))
    req_edit.user = admin_user
    resp_edit = khata_views.field_agent_edit(req_edit, agent_id=agent.id)
    assert resp_edit.status_code == 200, f"Expected 200 on field_agent_edit, got {resp_edit.status_code}"
    content_edit = resp_edit.content.decode('utf-8')
    assert 'Agent Control Center' in content_edit, "Missing 'Agent Control Center' in agent_edit"
    assert 'btn-brand' in content_edit, "Missing btn-brand in agent_edit"
    print("[PASS] 4. GET /app/agents/<id>/edit/ returned 200 with CRM styling")

    # 6. Re-check action buttons in agent_list with existing agent
    resp_list2 = khata_views.field_agent_list(req_list)
    content_list2 = resp_list2.content.decode('utf-8')
    assert 'bi-pencil' in content_list2, "Missing bi-pencil in agent list rows"
    assert 'bi-link-45deg' in content_list2, "Missing bi-link-45deg in agent list rows"
    assert 'btn-outline-primary' in content_list2, "Missing btn-outline-primary edit button"
    assert f'/app/agents/{agent.id}/edit/' in content_list2, "Agent name is not linked to edit route"
    print("[PASS] 5. Verified action icons (bi-pencil, bi-link-45deg) and linked agent name in list rows")

    # 7. Cross-tenant isolation check
    other_admin = User.objects.filter(is_superuser=True).exclude(id=admin_user.id).first()
    if not other_admin:
        other_admin = User.objects.create_superuser(username='other_admin_tenant', email='other@example.com', password='password123')
    req_cross = factory.get(reverse('khataapp:field_agent_edit', args=[agent.id]))
    req_cross.user = other_admin
    try:
        from django.http import Http404
        resp_cross = khata_views.field_agent_edit(req_cross, agent_id=agent.id)
        # Should raise 404 or return 404
        assert resp_cross.status_code == 404, f"Expected 404 for cross-tenant access, got {resp_cross.status_code}"
    except Http404:
        pass
    print("[PASS] 6. Cross-tenant access safely rejected with 404")

    # 8. Regression checks on core modules
    from crm.views import CRMDashboardView
    req_crm = factory.get(reverse('crm:dashboard'))
    req_crm.user = admin_user
    view_crm = CRMDashboardView.as_view()
    resp_crm = view_crm(req_crm)
    assert resp_crm.status_code == 200, f"CRM dashboard regression failed with {resp_crm.status_code}"
    print("[PASS] 7. CRM Dashboard regression check returned 200 OK")

    print("\nALL STEP 13 CHECKS PASSED SUCCESSFULLY!")

if __name__ == '__main__':
    test_step13_field_agent_ui()
