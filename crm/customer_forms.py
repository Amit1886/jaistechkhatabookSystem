from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views import View

from crm.forms import CustomerCreateForm, CustomerUpdateForm
from crm.models import CustomerProfile
from khataapp.forms import PartyForm
from khataapp.models import Party


class CustomerCreateView(LoginRequiredMixin, View):
    template_name = "crm/customer_form.html"

    def _render_form(self, request, user_form=None, party_form=None):
        user_form = user_form or CustomerCreateForm(user=request.user)
        party_form = party_form or PartyForm(fixed_party_type="customer")
        party_form.fields["email"].required = True
        return render(request, self.template_name, {
            "form": user_form,
            "party_form": party_form,
            "page_title": "Add Customer",
            "page_subtitle": "Customer identity, business details, contact and account settings.",
            "submit_label": "Create Customer",
            "can_set_staff": request.user.is_superuser,
            "is_edit": False,
        })

    def get(self, request):
        return self._render_form(request)

    def post(self, request):
        User = get_user_model()
        user_form = CustomerCreateForm(request.POST, user=request.user)
        party_form = PartyForm(request.POST, fixed_party_type="customer")
        party_form.fields["email"].required = True
        user_valid = user_form.is_valid()
        party_valid = party_form.is_valid()
        if not user_valid or not party_valid:
            return self._render_form(request, user_form, party_form)

        email = party_form.cleaned_data["email"].strip()
        mobile = party_form.cleaned_data.get("mobile", "").strip()
        company = user_form.cleaned_data.get("company")
        if company is None:
            company = getattr(getattr(request.user, "userprofile", None), "company", None)
        username = (request.POST.get("username") or "").strip()
        if not username:
            username = email.split("@", 1)[0] or f"customer_{timezone.now():%Y%m%d%H%M%S}"
        base_username = username
        counter = 1
        while User.objects.filter(username=username).exists():
            username = f"{base_username}_{counter}"
            counter += 1

        candidates = Party.objects.filter(owner=request.user, party_type="customer")
        identity = Q()
        has_identity = False
        if email:
            identity |= Q(email__iexact=email)
            has_identity = True
        if mobile:
            identity |= Q(mobile=mobile)
            has_identity = True
        candidates = candidates.filter(identity).order_by("pk") if has_identity else Party.objects.none()
        matches = list(candidates[:2])
        if len(matches) > 1:
            party_form.add_error(None, "More than one existing party matches this contact. Resolve the duplicate before creating a CRM customer.")
            return self._render_form(request, user_form, party_form)
        existing_party = matches[0] if matches else None
        if existing_party and CustomerProfile.objects.filter(party=existing_party).exists():
            party_form.add_error(None, "This party is already linked to a CRM customer. Open the existing customer instead of creating a duplicate.")
            return self._render_form(request, user_form, party_form)

        with transaction.atomic():
            customer_user = User.objects.create_user(
                username=username,
                email=email,
                first_name=user_form.cleaned_data["first_name"],
                last_name=user_form.cleaned_data["last_name"],
                password=None,
            )
            if mobile and hasattr(customer_user, "mobile"):
                customer_user.mobile = mobile
                customer_user.save(update_fields=["mobile"])
            if request.user.is_superuser and user_form.cleaned_data.get("is_staff"):
                customer_user.is_staff = True
                customer_user.save(update_fields=["is_staff"])

            if existing_party:
                party_form.instance = existing_party
            party = party_form.save(commit=False)
            party.owner = request.user
            party.party_type = "customer"
            party.save()
            party_form.save_m2m()
            CustomerProfile.objects.create(
                user=customer_user,
                company=company,
                party=party,
                lifecycle_stage=user_form.cleaned_data.get("lifecycle_stage", ""),
            )

        messages.success(
            request,
            f"Customer '{customer_user.get_full_name() or customer_user.username}' created successfully.",
        )
        return redirect("crm:customers_list")


class CustomerUpdateView(LoginRequiredMixin, View):
    template_name = "crm/customer_form.html"

    def _get_customer(self, request, pk):
        customer = get_object_or_404(
            CustomerProfile.objects.select_related("user", "party"),
            pk=pk,
        )
        company = getattr(getattr(request.user, "userprofile", None), "company", None)
        if not request.user.is_superuser and (
            company is None or customer.company_id != getattr(company, "pk", None)
        ):
            raise PermissionDenied("This customer does not belong to your company.")
        return customer

    def _render_form(self, request, customer, user_form=None, party_form=None):
        user_form = user_form or CustomerUpdateForm(instance=customer, user=request.user)
        party_form = party_form or PartyForm(
            instance=customer.party,
            fixed_party_type="customer",
            initial={
                "name": customer.user.get_full_name() or customer.user.username,
                "email": customer.user.email,
                "mobile": getattr(customer.user, "mobile", ""),
            } if customer.party_id is None else None,
        )
        party_form.fields["email"].required = True
        return render(request, self.template_name, {
            "form": user_form,
            "party_form": party_form,
            "customer": customer,
            "page_title": "Edit Customer",
            "page_subtitle": "Update customer identity, business details and CRM settings.",
            "submit_label": "Save Customer",
            "can_set_staff": False,
            "is_edit": True,
        })

    def get(self, request, pk):
        customer = self._get_customer(request, pk)
        return self._render_form(request, customer)

    def post(self, request, pk):
        customer = self._get_customer(request, pk)
        user_form = CustomerUpdateForm(request.POST, instance=customer, user=request.user)
        party_form = PartyForm(
            request.POST,
            instance=customer.party,
            fixed_party_type="customer",
        )
        party_form.fields["email"].required = True
        user_valid = user_form.is_valid()
        party_valid = party_form.is_valid()
        if not user_valid or not party_valid:
            return self._render_form(request, customer, user_form, party_form)

        with transaction.atomic():
            user = customer.user
            user.first_name = user_form.cleaned_data["first_name"]
            user.last_name = user_form.cleaned_data["last_name"]
            user.email = party_form.cleaned_data["email"]
            update_fields = ["first_name", "last_name", "email"]
            if hasattr(user, "mobile"):
                user.mobile = party_form.cleaned_data.get("mobile", "")
                update_fields.append("mobile")
            user.save(update_fields=update_fields)

            party = party_form.save(commit=False)
            if not party.pk:
                party.owner = request.user
            party.party_type = "customer"
            party.save()
            party_form.save_m2m()
            customer.party = party
            customer.lifecycle_stage = user_form.cleaned_data.get("lifecycle_stage", "")
            update_profile_fields = ["party", "lifecycle_stage"]
            if request.user.is_superuser:
                customer.company = user_form.cleaned_data.get("company")
                update_profile_fields.append("company")
            customer.save(update_fields=update_profile_fields)

        messages.success(request, "Customer and associated party details updated.")
        return redirect("crm:customer_detail", pk=customer.pk)
