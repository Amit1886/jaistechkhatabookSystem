import os

p = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\commerce\views.py"
with open(p, "rb") as f:
    content = f.read()

target = b"""@login_required\r
def whatsapp_order_inbox(request):\r
    status = (request.GET.get("status") or "all").strip().lower()\r
    q = (request.GET.get("q") or "").strip()\r
\r
    base_qs = WhatsAppOrderInbox.objects.filter(owner=request.user)\r
    inbox_qs = base_qs.select_related("party", "order", "whatsapp_account")\r
\r
    valid_statuses = {choice[0] for choice in WhatsAppOrderInbox.STATUS_CHOICES}\r
    if status in valid_statuses:\r
        inbox_qs = inbox_qs.filter(status=status)\r
    else:\r
        status = "all"\r
\r
    if q:\r
        inbox_qs = inbox_qs.filter(\r
            Q(customer_name__icontains=q)\r
            | Q(mobile_number__icontains=q)\r
            | Q(raw_message__icontains=q)\r
            | Q(party__name__icontains=q)\r
        )\r
\r
    status_counts = {key: base_qs.filter(status=key).count() for key, _label in WhatsAppOrderInbox.STATUS_CHOICES}\r
    status_counts["all"] = base_qs.count()\r
    urgent_count = status_counts.get("new", 0) + status_counts.get("manual_review", 0)\r
\r
    inbox = list(inbox_qs[:200])\r
    parsed_total = 0\r
    missing_total = 0\r
    for entry in inbox:\r
        items = entry.parsed_items if isinstance(entry.parsed_items, list) else []\r
        parsed_total += len(items)\r
        missing_total += sum(1 for item in items if isinstance(item, dict) and not item.get("matched"))\r
\r
    return render(\r
        request,\r
        "commerce/whatsapp_order_inbox.html",\r
        {\r
            "inbox": inbox,\r
            "status_filter": status,\r
            "q": q,\r
            "status_counts": status_counts,\r
            "urgent_count": urgent_count,\r
            "parsed_total": parsed_total,\r
            "missing_total": missing_total,\r
        },\r
    )"""

replacement = b"""@login_required\r
def whatsapp_order_inbox(request):\r
    from commerce.inbox_views import whatsapp_order_inbox as _inbox_impl\r
    return _inbox_impl(request)"""

if target in content:
    content = content.replace(target, replacement, 1)
    with open(p, "wb") as f:
        f.write(content)
    print("Replaced successfully")
else:
    print("Target not found directly in binary content")

