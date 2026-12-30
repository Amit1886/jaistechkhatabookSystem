from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from crm.models import CustomerProfile
from khataapp.forms import PartyForm
from khataapp.models import Party


class PartyFormTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(
            username="party-owner",
            email="owner@example.test",
            password="test-password",
        )

    def valid_data(self, **overrides):
        data = {
            "name": "Northwind Traders",
            "party_type": "customer",
            "alias": "Northwind",
            "print_name": "Northwind Traders",
            "party_group": "Retail",
            "customer_category": "Wholesale",
            "opening_balance": "125.50",
            "previous_year_balance": "50.00",
            "balance_type": "DR",
            "address": "1 Main Street",
            "address_2": "Suite 2",
            "address_3": "Market Road",
            "address_4": "Near station",
            "country": "India",
            "state": "Maharashtra",
            "pincode_text": "400001",
            "dealer_type": "Regular",
            "gst": "27AAPFU0939F1ZV",
            "tin": "TIN-01",
            "ward": "Ward 2",
            "cst_no": "CST-01",
            "lst_no": "LST-01",
            "lbt_no": "LBT-01",
            "ie_code": "1234567890",
            "email": "accounts@northwind.example",
            "mobile": "+919876543210",
            "whatsapp_number": "+919876543210",
            "sms_number": "+919876543210",
            "telephone": "02212345678",
            "fax": "02212345679",
            "contact_person": "Alex",
            "transport": "Northwind Freight",
            "station": "Mumbai",
            "distance_km": "12.50",
            "aadhaar_number": "123456789012",
            "pan": "ABCDE1234F",
            "bank_name": "Example Bank",
            "bank_account_number": "9876543210",
            "ifsc_code": "HDFC0001234",
            "swift_code": "HDFCINBB",
            "upi_id": "northwind@example",
            "credit_period": "30",
            "enable_email_query": "on",
            "enable_sms_query": "on",
            "notes": "Preferred delivery before noon.",
            "multiple_aliases": "NW Traders\nNorthwind Co",
            "optional_fields_data": "Route: West\nAccount manager: Alex",
        }
        data.update(overrides)
        return data

    def test_create_and_update_persists_business_fields(self):
        form = PartyForm(self.valid_data())
        self.assertTrue(form.is_valid(), form.errors)
        party = form.save(commit=False)
        party.owner = self.owner
        party.save()
        form.save_m2m()

        party.refresh_from_db()
        self.assertEqual(party.party_type, "customer")
        self.assertEqual(party.address, "1 Main Street")
        self.assertEqual(party.address_4, "Near station")
        self.assertEqual(str(party.opening_balance), "125.50")
        self.assertEqual(party.balance_type, "DR")
        self.assertEqual(party.aliases, ["NW Traders", "Northwind Co"])
        self.assertEqual(party.optional_fields, {"Route": "West", "Account manager": "Alex"})
        self.assertEqual(party.pan, "ABCDE1234F")
        self.assertEqual(party.aadhaar_number, "123456789012")
        self.assertTrue(party.enable_email_query)

        update_data = self.valid_data(name="Northwind Updated", notes="Updated note.")
        update_form = PartyForm(update_data, instance=party)
        self.assertTrue(update_form.is_valid(), update_form.errors)
        update_form.save()
        party.refresh_from_db()
        self.assertEqual(party.name, "Northwind Updated")
        self.assertEqual(party.notes, "Updated note.")

    def test_validates_tax_identity_pin_and_numeric_inputs(self):
        invalid_cases = [
            {"gst": "NOT-A-GSTIN"},
            {"pan": "INVALID"},
            {"aadhaar_number": "1234"},
            {"pincode_text": "12345"},
            {"ifsc_code": "BAD"},
            {"swift_code": "BAD"},
            {"mobile": "123"},
            {"distance_km": "-1"},
            {"opening_balance": "-10"},
        ]
        for overrides in invalid_cases:
            with self.subTest(overrides=overrides):
                form = PartyForm(self.valid_data(**overrides))
                self.assertFalse(form.is_valid())

    def test_fixed_entity_type_cannot_be_changed_by_post_data(self):
        form = PartyForm(
            self.valid_data(party_type="supplier"),
            fixed_party_type="customer",
        )
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["party_type"], "customer")

    def test_supplier_and_customer_routes_preserve_entity_type_and_owner(self):
        admin = get_user_model().objects.create_superuser(
            username="party-admin",
            email="party-admin@example.test",
            password="test-password",
        )
        self.client.force_login(admin)
        response = self.client.post(
            reverse("khataapp:add_supplier"),
            self.valid_data(party_type="customer", name="Supplier Ltd", mobile="", whatsapp_number="", sms_number="", telephone=""),
        )
        self.assertEqual(response.status_code, 302)
        supplier = Party.objects.get(name="Supplier Ltd")
        self.assertEqual(supplier.party_type, "supplier")
        self.assertEqual(supplier.owner_id, admin.pk)

    def test_party_edit_is_scoped_to_owner(self):
        other_owner = get_user_model().objects.create_user(
            username="other-party-owner",
            email="other@example.test",
            password="test-password",
        )
        party = Party.objects.create(owner=other_owner, name="Private party", party_type="customer")
        self.client.force_login(self.owner)
        response = self.client.get(reverse("khataapp:edit_party", args=[party.pk]))
        self.assertEqual(response.status_code, 404, response.get("Location"))

    def test_party_detail_does_not_expose_bank_account_number(self):
        party = Party.objects.create(
            owner=self.owner,
            name="Private bank details",
            party_type="customer",
            bank_account_number="9876543210",
        )
        self.client.force_login(self.owner)

        response = self.client.get(reverse("khataapp:party_view", args=[party.pk]))

        self.assertEqual(response.status_code, 200, response.get("Location"))
        self.assertNotContains(response, "9876543210")


class CanonicalCustomerWorkflowTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(
            username="customer-admin",
            email="customer-admin@example.test",
            password="test-password",
        )
        self.client.force_login(self.admin)

    def customer_data(self, **overrides):
        data = {
            "first_name": "Ada",
            "last_name": "Lovelace",
            "username": "ada-lovelace",
            "name": "Ada Lovelace",
            "party_type": "supplier",
            "email": "ada@example.test",
            "mobile": "9876543210",
            "address": "12 Analytical Engine Way",
            "state": "Maharashtra",
            "country": "India",
            "pincode_text": "400001",
            "gst": "27AAPFU0939F1ZV",
            "pan": "ABCDE1234F",
            "bank_account_number": "987654321012",
            "opening_balance": "125.50",
            "previous_year_balance": "50.00",
            "balance_type": "DR",
        }
        data.update(overrides)
        return data

    def test_crm_create_persists_party_and_profile_through_canonical_form(self):
        response = self.client.post(
            reverse("crm:customer_create"),
            self.customer_data(),
        )

        self.assertEqual(
            response.status_code,
            302,
            f"Customer errors: {response.context['form'].errors}; "
            f"Party errors: {response.context['party_form'].errors}",
        )
        customer = CustomerProfile.objects.select_related("user", "party").get(
            user__email="ada@example.test"
        )
        self.assertEqual(customer.party.party_type, "customer")
        self.assertEqual(customer.party.owner_id, self.admin.pk)
        self.assertEqual(customer.party.name, "Ada Lovelace")
        self.assertEqual(customer.party.address, "12 Analytical Engine Way")
        self.assertEqual(customer.party.opening_balance, "125.50")
        self.assertEqual(customer.party.bank_account_number, "987654321012")
        self.assertEqual(
            get_user_model().objects.filter(mobile="9876543210").count(),
            1,
        )

    def test_customer_edit_updates_shared_party_fields_and_detail_hides_bank_account(self):
        self.client.post(reverse("crm:customer_create"), self.customer_data())
        customer = CustomerProfile.objects.get(user__email="ada@example.test")
        update_data = self.customer_data(
            first_name="Augusta",
            name="Augusta King",
            address="Updated address",
            bank_account_number="111122223333",
            opening_balance="200.00",
        )

        response = self.client.post(
            reverse("crm:customer_edit", args=[customer.pk]),
            update_data,
        )

        self.assertEqual(response.status_code, 302)
        customer.refresh_from_db()
        customer.party.refresh_from_db()
        self.assertEqual(customer.user.first_name, "Augusta")
        self.assertEqual(customer.party.name, "Augusta King")
        self.assertEqual(customer.party.address, "Updated address")
        self.assertEqual(customer.party.opening_balance, "200.00")

        detail_response = self.client.get(
            reverse("crm:customer_detail", args=[customer.pk])
        )
        self.assertEqual(detail_response.status_code, 200)
        self.assertNotContains(detail_response, "111122223333")

    def test_customer_edit_is_not_available_to_a_user_outside_its_company(self):
        self.client.post(reverse("crm:customer_create"), self.customer_data())
        customer = CustomerProfile.objects.get(user__email="ada@example.test")
        other_user = get_user_model().objects.create_user(
            username="other-customer-editor",
            email="other-editor@example.test",
            password="test-password",
        )
        self.client.force_login(other_user)

        response = self.client.get(
            reverse("crm:customer_edit", args=[customer.pk])
        )

        self.assertEqual(response.status_code, 403)
