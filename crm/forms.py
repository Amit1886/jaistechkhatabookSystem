from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserChangeForm, UserCreationForm
from crm.models import CustomerProfile

User = get_user_model()


class CustomerCreateForm(forms.ModelForm):
    first_name = forms.CharField(max_length=150, required=True)
    last_name = forms.CharField(max_length=150, required=False)
    email = forms.EmailField(required=True)
    mobile = forms.CharField(max_length=20, required=False)
    lifecycle_stage = forms.CharField(max_length=50, required=False, initial="")

    class Meta:
        model = CustomerProfile
        fields = ["company", "lifecycle_stage", "metadata"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["company"].required = False


class CustomerUpdateForm(forms.ModelForm):
    first_name = forms.CharField(max_length=150, required=True)
    last_name = forms.CharField(max_length=150, required=False)
    email = forms.EmailField(required=True)
    mobile = forms.CharField(max_length=20, required=False)
    lifecycle_stage = forms.CharField(max_length=50, required=False)

    class Meta:
        model = CustomerProfile
        fields = ["company", "lifecycle_stage", "metadata"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.user:
            self.fields["first_name"].initial = self.instance.user.first_name
            self.fields["last_name"].initial = self.instance.user.last_name
            self.fields["email"].initial = self.instance.user.email
            self.fields["mobile"].initial = getattr(self.instance.user, "mobile", "")
