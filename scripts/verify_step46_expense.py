import os
import sys
import django
from decimal import Decimal

BASE_DIR = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
sys.path.insert(0, BASE_DIR)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from django.urls import reverse
from accounts.models import Expense, ExpenseCategory

def test_expense_workflows():
    print("======================================================")
    print("STEP 46 VERIFICATION: EXPENSE LIST & CREATE SMART UI")
    print("======================================================")
    User = get_user_model()
    user_a = User.objects.filter(is_superuser=True).first() or User.objects.first()
    user_b = User.objects.exclude(id=user_a.id).first()
    if not user_b:
        user_b = User.objects.create_user(username="tenant_b", email="b@test.com", password="password123")

    # 1. Unauthenticated checks
    anon_client = Client()
    get_list_anon = anon_client.get(reverse("accounts:expense_list"))
    get_create_anon = anon_client.get(reverse("accounts:expense_create"))
    print(f"Unauthenticated List GET: {get_list_anon.status_code} (Redirected: {get_list_anon.status_code == 302})")
    print(f"Unauthenticated Create GET: {get_create_anon.status_code} (Redirected: {get_create_anon.status_code == 302})")
    assert get_list_anon.status_code == 302
    assert get_create_anon.status_code == 302

    # 2. Authenticated user A checks
    client_a = Client()
    client_a.force_login(user_a)

    # 2a. GET expense create form
    create_page = client_a.get(reverse("accounts:expense_create"))
    print(f"User A GET expense_create: HTTP {create_page.status_code}")
    assert create_page.status_code == 200
    create_html = create_page.content.decode("utf-8", errors="ignore")
    assert "ds-page" in create_html
    assert "btn-brand" in create_html
    assert "receipt_file" in create_html
    assert "amount_paid" in create_html

    # 2b. POST invalid expense (missing required category or fields)
    invalid_post = client_a.post(reverse("accounts:expense_create"), {
        "expense_date": "2026-11-06",
        "amount_paid": "500.00",
        "description": "No category test",
        # missing category and new_category
    })
    print(f"User A POST invalid expense: HTTP {invalid_post.status_code} (Re-rendered with error)")
    assert invalid_post.status_code == 200

    # 2c. POST valid expense with new category
    valid_post = client_a.post(reverse("accounts:expense_create"), {
        "expense_date": "2026-11-06",
        "amount_paid": "1250.50",
        "gst_amount": "50.00",
        "payment_mode": "upi",
        "vendor_name": "Bharat Petrol Hub",
        "invoice_number": "INV-STEP46-01",
        "new_category": "Logistics & Fuel",
        "description": "Fuel for distribution van trip",
    })
    print(f"User A POST valid expense: HTTP {valid_post.status_code} -> {valid_post.headers.get('Location')}")
    assert valid_post.status_code == 302
    created_expense = Expense.objects.filter(invoice_number="INV-STEP46-01", created_by=user_a).first()
    assert created_expense is not None
    print(f"Created Expense Record: {created_expense.expense_number} (Amount: ₹{created_expense.amount_paid}, Category: {created_expense.category.name})")

    # 3. GET Expense List page & filters
    list_page = client_a.get(reverse("accounts:expense_list"))
    print(f"User A GET expense_list: HTTP {list_page.status_code}")
    assert list_page.status_code == 200
    list_html = list_page.content.decode("utf-8", errors="ignore")
    assert "ds-page" in list_html
    assert "ds-metric-grid" in list_html
    assert "ds-table" in list_html
    assert created_expense.expense_number in list_html
    assert "Bharat Petrol Hub" in list_html

    # 3a. Filter search
    search_resp = client_a.get(reverse("accounts:expense_list"), {"q": "Bharat"})
    assert search_resp.status_code == 200
    search_html = search_resp.content.decode("utf-8", errors="ignore")
    assert created_expense.expense_number in search_html

    # 3b. CSV export
    csv_resp = client_a.get(reverse("accounts:expense_list"), {"export": "csv"})
    assert csv_resp.status_code == 200
    assert csv_resp["Content-Type"] == "text/csv"
    assert created_expense.expense_number in csv_resp.content.decode("utf-8", errors="ignore")
    print("CSV Export verified successfully!")

    # 4. Detail Page
    detail_page = client_a.get(reverse("accounts:expense_detail", kwargs={"pk": created_expense.pk}))
    print(f"User A GET expense_detail: HTTP {detail_page.status_code}")
    assert detail_page.status_code == 200

    # 5. Cross-tenant isolation verification
    client_b = Client()
    client_b.force_login(user_b)
    # User B list must not show User A's expense
    b_list = client_b.get(reverse("accounts:expense_list"))
    b_list_html = b_list.content.decode("utf-8", errors="ignore")
    assert created_expense.expense_number not in b_list_html
    print("Cross-tenant List Isolation: PASS (User B cannot see User A's expense)")

    # User B direct detail access must be 404
    b_detail = client_b.get(reverse("accounts:expense_detail", kwargs={"pk": created_expense.pk}))
    print(f"Cross-tenant Detail Isolation: HTTP {b_detail.status_code} (User B denied access to User A's expense)")
    assert b_detail.status_code == 404

    # User B delete attempt must be 404
    b_delete = client_b.post(reverse("accounts:expense_delete", kwargs={"pk": created_expense.pk}))
    assert b_delete.status_code == 404
    print("Cross-tenant Delete Isolation: PASS (User B cannot delete User A's expense)")

    # Clean up test expense
    created_expense.delete()
    print("Test expense cleaned up.")

    print("\n======================================================")
    print("ALL STEP 46 EXPENSE VERIFICATION CHECKS PASSED!")
    print("======================================================")
    return True

if __name__ == "__main__":
    test_expense_workflows()

