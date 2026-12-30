import os

views_path = os.path.join(os.path.dirname(__file__), "..", "pos", "views.py")

with open(views_path, "r", encoding="utf-8") as f:
    text = f.read()

target = """        ctx["gateway_configured"] = gateway_configured
        ctx["gateway_name"] = gateway_name
        return ctx"""

replacement = """        ctx["gateway_configured"] = gateway_configured
        ctx["gateway_name"] = gateway_name
        terminal = None
        if user and user.is_authenticated:
            terminal = POSTerminal.objects.filter(user=user, is_active=True).first()
            if not terminal and (user.is_superuser or user.is_staff):
                terminal = POSTerminal.objects.filter(is_active=True).first()
        ctx["terminal"] = terminal
        ctx["terminal_id"] = terminal.id if terminal else None
        return ctx"""

assert target in text, "Target in POSView not found"
text = text.replace(target, replacement, 1)

with open(views_path, "w", encoding="utf-8") as f:
    f.write(text)

print("Updated POSView context with terminal successfully!")

