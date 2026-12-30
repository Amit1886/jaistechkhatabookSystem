import os
import sys

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["DESKTOP_MODE"] = "1"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "1"
sys.path.insert(0, ".")

import django
django.setup()

from django.test.utils import setup_test_environment
setup_test_environment()

from django.test import Client
from django.urls import reverse
from crm.models import CustomerProfile, Deal, Pipeline, PipelineStage
from core_settings.models import CompanySettings
from accounts.models import User, UserProfile

print("--- Running Isolated Acceptance Verification Script ---")

# 1. URL Reversals
inv_url = reverse("commerce:invoice_view", args=[42])
ord_url = reverse("commerce:order_detail", args=[99])
assert inv_url == "/commerce/invoices/42/", f"Expected /commerce/invoices/42/, got {inv_url}"
assert ord_url == "/commerce/orders/99/", f"Expected /commerce/orders/99/, got {ord_url}"
print("[PASS] Fix 1: invoice_view and order_detail URLs reverse correctly.")

company1, _ = CompanySettings.objects.get_or_create(company_name="Acceptance Co 1")
company2, _ = CompanySettings.objects.get_or_create(company_name="Acceptance Co 2")

u1, _ = User.objects.get_or_create(username="acc_test_runner_1", defaults={"email": "acc_runner1@example.com"})
p1, _ = UserProfile.objects.get_or_create(user=u1, defaults={"company": company1})
if p1.company != company1:
    p1.company = company1
    p1.save()

u2, _ = User.objects.get_or_create(username="acc_test_runner_2", defaults={"email": "acc_runner2@example.com"})
p2, _ = UserProfile.objects.get_or_create(user=u2, defaults={"company": company2})
if p2.company != company2:
    p2.company = company2
    p2.save()

# Clean previous test records
CustomerProfile.objects.filter(company__in=[company1, company2]).delete()

# Create 60 customers for Co 1 to test 25 pagination threshold
created_users = []
cust_list = []
for i in range(60):
    u_c, created = User.objects.get_or_create(username=f"acc_cust_pg_{i}", defaults={"email": f"acc_cust_pg_{i}@example.com"})
    if created:
        created_users.append(u_c)
    cust_list.append(CustomerProfile(user=u_c, company=company1, lifecycle_stage="lead" if i % 2 == 0 else "customer"))
CustomerProfile.objects.bulk_create(cust_list)
c1_count = len(cust_list)

# Create 5 customers for Co 2 (tenant isolation test)
cust_list_2 = []
for i in range(5):
    u_c2, created = User.objects.get_or_create(username=f"acc_co2_cust_{i}", defaults={"email": f"acc_co2_cust_{i}@example.com"})
    if created:
        created_users.append(u_c2)
    cust_list_2.append(CustomerProfile(user=u_c2, company=company2))
CustomerProfile.objects.bulk_create(cust_list_2)
c2_count = len(cust_list_2)

# Create Pipeline & Deals
pipeline, _ = Pipeline.objects.get_or_create(name="Acceptance Pipeline", company=company1)
stage, _ = PipelineStage.objects.get_or_create(pipeline=pipeline, name="Deal Stage 1", defaults={"sort_order": 1})
Deal.objects.filter(customer__company=company1).delete()

c1 = CustomerProfile.objects.filter(company=company1).first()
deal_list = []
for i in range(35):
    deal_list.append(Deal(title=f"Acc Deal {i}", customer=c1, pipeline=pipeline, stage=stage, value=100 * (i + 1), company=company1))
Deal.objects.bulk_create(deal_list)

print("Test fixtures prepared.")

client1 = Client()
client1.force_login(u1)

# 3. Test CustomersListView Pagination
res1 = client1.get("/crm/customers/?page=1")
assert res1.status_code == 200, f"Expected 200, got {res1.status_code}"
assert len(res1.context["customers"]) == 25, f"Expected 25 items on page 1, got {len(res1.context['customers'])}"
assert res1.context["total_count"] == 60, f"Expected total 60, got {res1.context['total_count']}"
assert res1.context["page_obj"].has_next() is True
assert res1.context["page_obj"].has_previous() is False
assert "page=2" in res1.content.decode("utf-8")
print("[PASS] CustomersListView: Page 1 (25 records of 60, has_next=True, has_previous=False)")

res2 = client1.get("/crm/customers/?page=2")
assert res2.status_code == 200
assert len(res2.context["customers"]) == 25
assert res2.context["page_obj"].has_next() is True
assert res2.context["page_obj"].has_previous() is True
print("[PASS] CustomersListView: Page 2 (25 records, has_next=True, has_previous=True)")

res3 = client1.get("/crm/customers/?page=3")
assert res3.status_code == 200
assert len(res3.context["customers"]) == 10
assert res3.context["page_obj"].has_next() is False
assert res3.context["page_obj"].has_previous() is True
print("[PASS] CustomersListView: Page 3 (10 remaining records, has_next=False, has_previous=True)")

# 4. Out-of-bounds page handling
res_oob = client1.get("/crm/customers/?page=999")
assert res_oob.status_code == 200
assert res_oob.context["page_obj"].number == 3, f"Expected page 3 for out-of-bounds page, got {res_oob.context['page_obj'].number}"
print("[PASS] CustomersListView: Out-of-bounds page safely clamped to last page.")

# 5. Filter parameter preservation
res_filt = client1.get("/crm/customers/?page=2&stage=lead&q=acc_cust")
assert res_filt.status_code == 200
extra = res_filt.context["extra_query"]
assert "stage=lead" in extra
assert "q=acc_cust" in extra
assert "page=" not in extra
# Verify extra_query appears in pagination links in HTML output
html_filt = res_filt.content.decode("utf-8")
assert "stage=lead" in html_filt
print(f"[PASS] CustomersListView: Filter parameters preserved ({extra})")

# 6. DealListView Pagination
res_deal = client1.get(f"/crm/deals/?page=1&pipeline={pipeline.id}")
assert res_deal.status_code == 200
assert len(res_deal.context["deals"]) == 25
assert res_deal.context["total_count"] == 35
assert res_deal.context["page_obj"].has_next() is True
assert "page=2" in res_deal.content.decode("utf-8")
print(f"[PASS] DealListView: Page 1 (25 records of {res_deal.context['total_count']})")

res_deal2 = client1.get(f"/crm/deals/?page=2&pipeline={pipeline.id}")
assert res_deal2.status_code == 200
assert len(res_deal2.context["deals"]) == 10
assert f"pipeline={pipeline.id}" in res_deal2.context["extra_query"]
print("[PASS] DealListView: Page 2 (10 remaining records, query preserved)")

# 7. Tenant Isolation
client2 = Client()
client2.force_login(u2)
res_t = client2.get("/crm/customers/")
assert res_t.status_code == 200
assert res_t.context["total_count"] == 5, f"Expected 5 records for Company 2, got {res_t.context['total_count']}"
assert len(res_t.context["customers"]) == 5
print("[PASS] Tenant Isolation: User in Company 2 sees exactly 5 records, 0 leakage from Company 1.")

# Clean up test fixtures
CustomerProfile.objects.filter(company__in=[company1, company2]).delete()
Deal.objects.filter(customer__company__in=[company1, company2]).delete()
for cu in created_users:
    cu.delete()

print("--- ALL 8 ACCEPTANCE VERIFICATIONS PASSED SUCCESSFULLY ---")
