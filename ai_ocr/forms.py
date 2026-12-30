from __future__ import annotations

from django import forms


class InvoiceImageUploadForm(forms.Form):
    ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff", ".pdf"}
    MAX_FILE_SIZE_BYTES = 15 * 1024 * 1024  # 15 MB

    image = forms.FileField(
        required=True,
        widget=forms.ClearableFileInput(
            attrs={"class": "form-control", "accept": "image/*,.pdf"}
        ),
    )

    def clean_image(self):
        f = self.cleaned_data.get("image")
        if not f:
            return f
        name = (getattr(f, "name", "") or "").lower()
        import os
        ext = os.path.splitext(name)[1]
        if ext not in self.ALLOWED_EXTENSIONS:
            raise forms.ValidationError(
                f"Unsupported file type '{ext}'. Allowed: PNG, JPG, WEBP, PDF."
            )
        if getattr(f, "size", 0) > self.MAX_FILE_SIZE_BYTES:
            raise forms.ValidationError("File size exceeds 15 MB limit.")
        return f

