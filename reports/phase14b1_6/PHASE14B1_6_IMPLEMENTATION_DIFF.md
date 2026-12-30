# PHASE 14B-1.6: IMPLEMENTATION DIFF REPORT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Phase:** 14B-1.6 — P1 GAP-01 Live Feed Security Remediation  
**Status:** Complete  

---

## 1. Modified File Summary

- **File Path:** `commerce/views.py`
- **Location:** Line 3522-3558
- **Net Diff:** Minimal surgical edit (36 lines changed).

---

## 2. Exact Git Diff

```diff
--- a/commerce/views.py
+++ b/commerce/views.py
@@ -3522,14 +3522,41 @@ def api_whatsapp_order_inbox(request):
+@login_required
 @require_GET
 def api_orders_live_feed(request):
-    owner_id = request.GET.get("owner_id")
-    owner = None
-    if request.user.is_authenticated:
-        owner = request.user
-    if not owner and owner_id:
-        owner = User.objects.filter(id=owner_id).first()
-
-    if not owner:
-        return JsonResponse({"error": "owner not resolved"}, status=400)
+    """
+    Live WhatsApp orders feed for dashboard cards.
+    Requires authentication and enforces strict owner, tenant, and role scoping.
+    """
+    user = request.user
+    owner_id_param = request.GET.get("owner_id")
+
+    # Resolve target owner strictly within authorized scope
+    if owner_id_param:
+        try:
+            target_id = int(owner_id_param)
+        except (ValueError, TypeError):
+            return JsonResponse({"error": "Invalid owner_id"}, status=400)
+
+        if target_id == user.id:
+            owner = user
+        elif user.is_superuser:
+            owner = User.objects.filter(id=target_id).first()
+            if not owner:
+                return JsonResponse({"error": "Target owner not found"}, status=404)
+        else:
+            # Check tenant-level authorization for organization managers/admins
+            from apps.platform.identity.models import TenantMembership
+            user_tenants = TenantMembership.objects.filter(
+                user=user, is_active=True
+            ).values_list("tenant_id", flat=True)
+
+            is_co_tenant = TenantMembership.objects.filter(
+                user_id=target_id, tenant_id__in=user_tenants, is_active=True
+            ).exists()
+
+            if is_co_tenant and (user.is_staff or erp_can_edit(user)):
+                owner = User.objects.filter(id=target_id).first()
+                if not owner:
+                    return JsonResponse({"error": "Target owner not found"}, status=404)
+            else:
+                return JsonResponse({"error": "Unauthorized owner access"}, status=403)
+    else:
+        owner = user
```

