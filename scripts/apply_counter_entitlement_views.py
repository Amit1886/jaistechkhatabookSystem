import os

pos_views_path = os.path.join(os.path.dirname(__file__), "..", "pos", "views.py")

with open(pos_views_path, "r", encoding="utf-8") as f:
    text = f.read()

# 1. Update pos_counters_list_view
target_ctx = """    ctx = {
        "counters": qs,
        "warehouses": warehouses,
        "staff_members": staff_members,
    }"""

replacement_ctx = """    max_counters = get_user_counter_limit(request.user)
    active_counters_count = qs.filter(is_active=True).count()
    ctx = {
        "counters": qs,
        "warehouses": warehouses,
        "staff_members": staff_members,
        "max_counters": max_counters,
        "active_counters_count": active_counters_count,
        "can_create_counter": active_counters_count < max_counters or request.user.is_superuser or request.user.is_staff,
    }"""

# 2. Update pos_counter_create_or_edit_view
target_create = """        if counter:
            counter.name = name"""

replacement_create = """        if not counter or (not counter.is_active and is_active):
            allowed, limit, active_c, err_msg = check_counter_entitlement(request.user, current_counter_id=counter.id if counter else None)
            if is_active and not allowed:
                messages.error(request, err_msg)
                return redirect("pos:counter_list")

        if counter:
            counter.name = name"""

# 3. Update pos_counter_toggle_active_view
target_toggle = """    counter.is_active = not counter.is_active
    counter.save(update_fields=["is_active"])"""

replacement_toggle = """    if not counter.is_active:
        allowed, limit, active_c, err_msg = check_counter_entitlement(request.user, current_counter_id=counter.id)
        if not allowed:
            return JsonResponse({"ok": False, "error": err_msg}, status=403)

    counter.is_active = not counter.is_active
    counter.save(update_fields=["is_active"])"""

assert target_ctx in text, "target_ctx not found"
assert target_create in text, "target_create not found"
assert target_toggle in text, "target_toggle not found"

text = text.replace(target_ctx, replacement_ctx, 1)
text = text.replace(target_create, replacement_create, 1)
text = text.replace(target_toggle, replacement_toggle, 1)

with open(pos_views_path, "w", encoding="utf-8") as f:
    f.write(text)

print("Updated pos/views.py successfully with counter entitlement!")

