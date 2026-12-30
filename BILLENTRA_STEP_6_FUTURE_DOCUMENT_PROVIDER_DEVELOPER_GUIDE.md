# BILLENTRA DEVELOPER GUIDE — REGISTERING FUTURE DOCUMENT PROVIDERS

To integrate any new ERP module or service with the Universal Document Platform:

1. **Register your `DocumentProviderContract`** in `printer_config/services/document_registry.py` (or in your app's `apps.py:ready()`):
   ```python
   from printer_config.services.document_registry import DocumentProviderContract, DocumentRegistry

   DocumentRegistry.register(
       DocumentProviderContract(
           provider_id="my_app.my_document",
           document_category="my_category",
           display_name="My Document",
           supported_formats=("html", "print", "pdf"),
           integrated_with_resolver=True,
       )
   )
   ```
2. **Resolve the user's selected template** in your view:
   ```python
   from printer_config.services.document_resolver import DocumentTemplateResolver
   tpl = DocumentTemplateResolver.resolve(document_category="my_category", user=request.user)
   ```
3. **Verify registration** by running:
   ```powershell
   python manage.py audit_document_integrations
   ```
