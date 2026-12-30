from __future__ import annotations

from django import forms
from django.utils.translation import gettext_lazy as _

from .models import VendorProductListing


class CheckoutForm(forms.Form):
    full_name = forms.CharField(max_length=200, label=_("Full Name"))
    email = forms.EmailField(label=_("Email"))
    mobile = forms.CharField(max_length=15, required=False, label=_("Mobile Number"))

    line1 = forms.CharField(max_length=255, label=_("Address"))
    line2 = forms.CharField(max_length=255, required=False, label=_("Address Line 2"))
    landmark = forms.CharField(max_length=255, required=False, label=_("Landmark"))
    pincode = forms.CharField(max_length=10, label=_("Pincode"))
    district = forms.CharField(max_length=80, required=False, label=_("District"))
    state = forms.CharField(max_length=80, required=False, label=_("State"))
    alternate_mobile = forms.CharField(max_length=15, required=False, label=_("Alternate Mobile"))
    latitude = forms.DecimalField(required=False, max_digits=9, decimal_places=6)
    longitude = forms.DecimalField(required=False, max_digits=9, decimal_places=6)

    coupon_code = forms.CharField(max_length=50, required=False, label=_("Coupon Code"))
    referrer_code = forms.CharField(max_length=24, required=False, label=_("Referral Code"))


class VendorLoginHintForm(forms.Form):
    # Placeholder (uses existing accounts login); kept for future.
    pass


class VendorProductListingForm(forms.ModelForm):
    class Meta:
        model = VendorProductListing
        fields = ["is_online", "title", "description", "price_override", "is_featured"]
        widgets = {
            "is_online": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
            "price_override": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "is_featured": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

class VendorProductCreateForm(forms.Form):
    master_product = forms.ChoiceField(
        required=False,
        widget=forms.Select(attrs={'class': 'form-select', 'id': 'masterProductSelect'}),
        help_text=_("Select an existing master product to link, or enter custom details below")
    )
    name = forms.CharField(max_length=200, label=_("Name"), widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': _('e.g. Organic Wheat Flour 5kg')}))
    sku = forms.CharField(max_length=64, label=_("SKU"), widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': _('e.g. SK-WHEAT-001')}))
    category = forms.ModelChoiceField(queryset=None, required=False, label=_("Category"), empty_label=_('-- Select Category --'), widget=forms.Select(attrs={'class': 'form-select'}))
    price = forms.DecimalField(max_digits=12, decimal_places=2, min_value=0, label=_("Price"), widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'placeholder': '0.00'}))
    mrp = forms.DecimalField(max_digits=12, decimal_places=2, min_value=0, required=False, label=_("MRP"), widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'placeholder': '0.00'}))
    stock = forms.IntegerField(min_value=0, initial=0, label=_("Stock"), widget=forms.NumberInput(attrs={'class': 'form-control'}))
    description = forms.CharField(required=False, label=_("Description"), widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3}))
    is_online = forms.BooleanField(required=False, initial=True, label=_("Online"), widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}))
    is_featured = forms.BooleanField(required=False, initial=False, label=_("Featured"), widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}))

    def __init__(self, *args, vendor=None, **kwargs):
        super().__init__(*args, **kwargs)
        from products.models import Category
        self.fields['category'].queryset = Category.objects.filter(is_active=True).order_by('name')

        # Populate master_product choices from authoritative commerce.Product master
        choices = [("", "-- Select From Existing Master Catalog --")]
        if vendor and getattr(vendor, "owner_id", None):
            from commerce.models import Product as CommerceProduct
            prods = CommerceProduct.objects.filter(owner_id=vendor.owner_id).order_by("name")
            for p in prods:
                label = f"{p.name} (SKU: {p.sku}) — ₹{p.price}"
                choices.append((str(p.id), label))
        self.fields['master_product'].choices = choices

