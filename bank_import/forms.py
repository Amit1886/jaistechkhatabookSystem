from __future__ import annotations

from django import forms
from bank_import.models import BankAccount


class BankStatementUploadForm(forms.Form):
    account = forms.ModelChoiceField(
        queryset=BankAccount.objects.none(),
        required=False,
        empty_label="-- Select Bank Account (Default to Primary) --",
        widget=forms.Select(attrs={"class": "form-select"}),
        help_text="Select connected corporate bank account to attach statement transactions"
    )
    file = forms.FileField(
        required=True,
        widget=forms.ClearableFileInput(attrs={"class": "form-control", "accept": ".csv,.xlsx"}),
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user:
            self.fields["account"].queryset = BankAccount.objects.filter(
                connection__owner=user,
                is_active=True
            ).select_related("connection", "connection__bank")

